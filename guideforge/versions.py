"""Inspectable immutable stage versions, explicit pins and validated patch commits."""
import json
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.paths import ensure_data,repo_root
from guideforge.locking import pipeline_lock
from guideforge.core.stage import StageResult
from guideforge.core.registry import get_stages
from guideforge.core.pipeline import result_token,stage_input_hash
from guideforge.db.repo import now,set_status
from guideforge.errors import GuideForgeError
from guideforge.job_runtime import open_job
from guideforge.platform_utils import atomic_text


def list_versions(job_id: str, *, config: Config | None = None, root: Path | None = None) -> list[dict[str,Any]]:
    with open_job(job_id,config=config,root=root) as ctx:
        rows=ctx.db.execute('SELECT * FROM job_stages WHERE job_id=? ORDER BY rowid',(job_id,)).fetchall();result=[]
        stages={s.name:s for s in get_stages()}
        for row in rows:
            stage=stages[row['stage']];folder=ctx.job_dir/f'{stage.order:02}_{stage.name}'/f"v{row['version']}"
            raw=json.loads((folder/'result.json').read_text(encoding='utf-8')) if (folder/'result.json').is_file() else {}
            pin=ctx.db.execute('SELECT value FROM kv WHERE key=?',(f'pin:{job_id}:{stage.name}',)).fetchone()
            result.append({'stage':stage.name,'version':row['version'],'created':row['started_at'],'done':(folder/'.done').is_file(),'input_hash':row['input_hash'],'pinned':bool(pin and int(pin[0])==row['version']),'patched':raw.get('patched',False)})
        return result


def use_version(job_id: str, stage: str, version: int, *, config: Config | None = None, root: Path | None = None) -> list[str]:
    rows=list_versions(job_id,config=config,root=root)
    if not any(r['stage']==stage and r['version']==version and r['done'] for r in rows):raise GuideForgeError('No finished version with that stage and number')
    with pipeline_lock(ensure_data(config or get_config(),root or repo_root())), open_job(job_id,config=config,root=root) as ctx:
        with ctx.db:ctx.db.execute('INSERT OR REPLACE INTO kv(key,value) VALUES (?,?)',(f'pin:{job_id}:{stage}',str(version)))
        set_status(ctx.db,job_id,'queued')
    stages=get_stages();order=next(s.order for s in stages if s.name==stage)
    return [s.name for s in stages if s.order>order]


def unpin(job_id: str, stage: str, *, config: Config | None = None, root: Path | None = None) -> None:
    if stage not in {s.name for s in get_stages()}:raise GuideForgeError('Unknown stage')
    with pipeline_lock(ensure_data(config or get_config(),root or repo_root())), open_job(job_id,config=config,root=root) as ctx:
        with ctx.db:ctx.db.execute('DELETE FROM kv WHERE key=?',(f'pin:{job_id}:{stage}',))
        set_status(ctx.db,job_id,'queued')


def write_patched_version(job_id: str, stage: str, result: StageResult, files: dict[str,Path | bytes | str], note: str, *, config: Config | None = None, root: Path | None = None, queue: bool = True) -> Path:
    with pipeline_lock(ensure_data(config or get_config(),root or repo_root())), open_job(job_id,config=config,root=root) as ctx:
        selected=next((s for s in get_stages() if s.name==stage),None)
        if selected is None:raise GuideForgeError('Unknown patch stage')
        tokens={}
        from guideforge.core.pipeline import current_result
        for earlier in get_stages():
            if earlier.order>=selected.order:break
            found=current_result(ctx.db,job_id,earlier,ctx.job_dir)
            if found:tokens[earlier.name]=result_token(*found)
        input_hash=stage_input_hash(selected,ctx,tokens)
        parent=ctx.job_dir/f'{selected.order:02}_{stage}';parent.mkdir(exist_ok=True)
        maximum=ctx.db.execute('SELECT MAX(version) FROM job_stages WHERE job_id=? AND stage=?',(job_id,stage)).fetchone()[0] or 0
        version=max([maximum,*[int(p.name[1:]) for p in parent.glob('v*') if p.name[1:].isdigit()]])+1
        folder=parent/f'v{version}';folder.mkdir()
        for relative,value in files.items():
            path=Path(relative)
            if path.is_absolute() or '..' in path.parts:raise GuideForgeError('Patch paths must stay inside the version folder')
            target=folder/path;target.parent.mkdir(parents=True,exist_ok=True)
            if isinstance(value,Path):shutil.copyfile(value,target)
            elif isinstance(value,bytes):target.write_bytes(value)
            else:atomic_text(target,value)
        if any(not (folder/relative).is_file() for relative in result.files.values()):raise GuideForgeError('Patch is missing a declared output file')
        result.patched=True;result.note=note
        atomic_text(folder/'result.json',json.dumps(asdict(result),indent=2,ensure_ascii=False))
        with ctx.db:
            ctx.db.execute('INSERT INTO job_stages(job_id,stage,version,status,input_hash,started_at,finished_at,result_path) VALUES (?,?,?,?,?,?,?,?)',(job_id,stage,version,result.status,input_hash,now(),now(),(folder/'result.json').relative_to(ctx.job_dir).as_posix()))
            ctx.db.execute('DELETE FROM kv WHERE key=?',(f'pin:{job_id}:{stage}',))
        atomic_text(folder/'.done',input_hash)
        if queue:set_status(ctx.db,job_id,'queued')
        return folder
