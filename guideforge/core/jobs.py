import json
import hashlib
import secrets
import string
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
from guideforge.config import Config, config_snapshot, get_config
from guideforge.core.hashing import load_style
from guideforge.core.quota import Quota
from guideforge.db.connection import connect, migrate
from guideforge.db.repo import now, source_used, transaction, approve_job as repo_approve
from guideforge.errors import DuplicateSource
from guideforge.locking import pipeline_lock,creation_lock
from guideforge.paths import ensure_data, repo_root, sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.urlnorm import normalize_source

def dry_config(config: Config) -> Config:
    data = config.model_dump()
    data["llm"]["provider"] = "fake"
    data["providers"] = {k: "export" if k=="publish" else "fake" for k in data["providers"]}
    data["platforms"]["mode"] = "export"
    data["publish"]["modes"]={p:"export" for p in data["publish"]["modes"]}
    data["publish"]["allow_public"]=False
    return Config.model_validate(data)

def create_job(source_url: str | None = None, *, config: Config | None = None, root: Path | None = None, model_overrides: dict[str,str] | None = None, style: str | None = None, force: bool = False, idea_id: int | None = None, notes: str | None = None, notes_file: Path | None = None, script_file: Path | None = None, source_style: str | None = None, source_summary: str = "", overrides: dict[str,Any] | None = None, media: list[Path] | None = None, media_mode: str = "as_is", defer_start: bool = False) -> str:
    root = root or repo_root()
    config = (config or get_config()).model_copy(deep=True)
    from guideforge.inputs import bounded_text
    owner=bounded_text(Path(script_file).read_text(encoding='utf-8'),6000,'Owner script') if script_file else ''
    note=Path(notes_file).read_text(encoding='utf-8') if notes_file else ''
    if notes is not None: note=(note.rstrip('\n')+'\n' if note else '')+notes
    note=bounded_text(note,4000,'Owner notes')
    if source_url:
        clean,key,kind=normalize_source(source_url)
    else:
        if note.strip() and not owner.strip():
            clean,key,kind='', 'brief:'+hashlib.sha256(note.encode('utf-8')).hexdigest()[:16], 'brief'
            source_summary=note[:600]
        elif not owner.strip():
            from guideforge.errors import GuideForgeError
            raise GuideForgeError('A script-only job needs --script-file')
        else:
            clean,key,kind='', 'script:'+hashlib.sha256(owner.encode('utf-8')).hexdigest()[:16], 'script' 
    data = ensure_data(config,root)
    from guideforge.activity import scope
    with creation_lock(data),scope(config,root):
        db = connect(data / "guideforge.db")
        try:
            migrate(db)
            if source_used(db,key) and not force:
                raise DuplicateSource("Source is a duplicate; use --force to create another job")
            from guideforge.style_profiles import resolve_style,source_summary as summarize_source
            auto=(style=='auto' or (not style and (source_style=='auto' or config.style.auto_pick)))
            if auto and not owner and not source_summary and clean:source_summary=summarize_source(clean,config,root)
            choice=resolve_style(config,root=root,explicit=style,source_style=source_style,summary=owner[:600] if owner else source_summary or note or clean,db=db)
            config.style.active=choice['name']
            _,style_hash = load_style(root / "style",config.style.active)
            Quota(db,config).check_and_increment("video")
            stamp = datetime.now(ZoneInfo(config.app.timezone)).strftime("%Y%m%d-%H%M%S")
            suffix = "".join(secrets.choice(string.ascii_lowercase+string.digits) for _ in range(6))
            job_id = f"{stamp}-{suffix}"
            folder = data / "jobs" / job_id
            folder.mkdir(parents=True)
            snapshot = config_snapshot(config)
            meta = {"job_id":job_id,"config":snapshot,"model_overrides":model_overrides or {},"style_hash":style_hash,"source_url":clean,"source_key":key,"source_kind":kind,"style_choice":choice,"overrides":overrides or {}}
            atomic_text(folder / "job.json",json.dumps(meta,indent=2,ensure_ascii=False))
            if note:atomic_text(folder/'notes.txt',note)
            if owner:atomic_text(folder/'owner_script.txt',owner)
            with transaction(db):
                db.execute("INSERT INTO jobs(id,idea_id,source_url,source_key,status,style_name,model_override_json,config_snapshot_json,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",(job_id,idea_id,clean,key,"running" if defer_start else "queued",config.style.active,json.dumps(model_overrides or {}),json.dumps(snapshot),now(),now()))
                if idea_id is not None:
                    db.execute("UPDATE ideas SET status='queued',job_id=? WHERE id=?",(job_id,idea_id))
            from guideforge.topics import jaccard,record_topic
            summary=source_summary or (owner.splitlines()[0] if owner else note)
            matches=[row[0] for row in db.execute('SELECT title FROM known_topics') if summary and jaccard(summary,row[0])>=.6]
            if matches:
                import logging
                logging.getLogger('guideforge').warning('This topic may already be covered: %s. Manual creation is allowed.',matches[0])
                meta['warnings']=['This topic may already be covered: '+matches[0]];atomic_text(folder/'job.json',json.dumps(meta,indent=2,ensure_ascii=False))
            from guideforge.topics import record_topic
            record_topic(db,source_summary or owner.splitlines()[0][:160] if owner else source_summary or clean,'job:'+job_id,clean)
            if overrides:
                from guideforge.job_overrides import set_job_overrides
                set_job_overrides(job_id,config=config,root=root,**overrides)
            if media:
                from guideforge.owner_media import add_media
                for file in media:add_media(job_id,[file],mode=media_mode,own=True,config=config,root=root)
            from guideforge.activity import emit
            emit(job_id,"job_created",data={"title":source_summary or clean or "Owner script"},config=config,root=root)
            emit(job_id,"style_chosen",data={"style":choice["name"],"reason":choice["reason"]},config=config,root=root)
            return job_id
        finally:
            db.close()

def approve_job(job_id: str, targets: list[dict[str,str]] | None = None, *, config: Config | None = None, root: Path | None = None) -> None:
    from guideforge.db.repo import get_job,set_status
    from guideforge.publishing import validate_targets
    config=config or get_config();data=ensure_data(config,root)
    with pipeline_lock(data):
        db=connect(data/'guideforge.db')
        try:
            migrate(db);job=get_job(db,job_id)
            if job['status'] not in {'awaiting_review','approved','published'}:
                from guideforge.errors import ApprovalRequired
                raise ApprovalRequired('Only a job awaiting review can be approved')
            snapshot=Config.model_validate(json.loads(job['config_snapshot_json']))
            # Modes and the public-enable switch are current machine policy, not stale snapshots.
            snapshot.publish=config.publish.model_copy(deep=True)
            from guideforge.config import get_platform_specs
            specs=get_platform_specs(root)
            chosen=targets if targets is not None else [{'platform':p,'mode':getattr(snapshot.publish.modes,p)} for p in snapshot.platforms.enabled if specs[p]['enabled']]
            if any(not specs.get(target.get('platform'),{}).get('enabled') for target in chosen):
                from guideforge.errors import ApprovalRequired
                raise ApprovalRequired('That platform is disabled')
            chosen=validate_targets(chosen,snapshot)
            with db:db.execute('INSERT OR REPLACE INTO approvals(job_id,targets_json,approved_at) VALUES (?,?,?)',(job_id,json.dumps(chosen),now()))
            set_status(db,job_id,'approved')
            from guideforge.activity import emit
            emit(job_id,'approved',config=config,root=root)
        finally:db.close()
