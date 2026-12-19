"""The single execution path for all present and future callers."""
import json
import sqlite3
import traceback
import time
from guideforge.activity import scope,emit,heartbeat
from guideforge import progress as activity_progress
from dataclasses import asdict
from pathlib import Path
from typing import Any
from guideforge.config import Config, get_config, get_platform_specs, redact
from guideforge.core.context import JobContext
from guideforge.core.hashing import digest, load_style
import hashlib
from guideforge.core.jobs import dry_config
from guideforge.core.registry import get_stages
from guideforge.core.stage import Stage, StageResult
from guideforge.db.connection import connect, migrate
from guideforge.db.repo import get_job, set_status, now
from guideforge.errors import ApprovalRequired, GuideForgeError, TransientError, LLMTransientError
from guideforge.locking import pipeline_lock
from guideforge.logging_setup import setup_logging
from guideforge.paths import ensure_data, repo_root
from guideforge.platform_utils import atomic_text
from guideforge.providers.registry import registry

def current_result(db: sqlite3.Connection, job_id: str, stage: Stage, job_dir: Path, *, require_files: bool = True) -> tuple[sqlite3.Row, StageResult, Path] | None:
    rows = db.execute("SELECT * FROM job_stages WHERE job_id=? AND stage=? AND status IN ('done','skipped') ORDER BY version DESC",(job_id,stage.name)).fetchall()
    pin=db.execute('SELECT value FROM kv WHERE key=?',(f'pin:{job_id}:{stage.name}',)).fetchone()
    if pin:
        rows=[row for row in rows if row['version']==int(pin[0])]
    for row in rows:
        folder = job_dir / f"{stage.order:02}_{stage.name}" / f"v{row['version']}"
        if (folder / ".done").is_file() and (folder / ".done").read_text(encoding="utf-8") == row['input_hash'] and (folder / "result.json").is_file():
            result = StageResult(**json.loads((folder / "result.json").read_text(encoding="utf-8")))
            if not require_files or all((folder / p).is_file() for p in result.files.values()):
                return row,result,folder
    return None


def result_token(row: sqlite3.Row, result: StageResult, folder: Path) -> str:
    from guideforge.core.hashing import primary_content_hash
    return primary_content_hash(folder,row['stage'])


def synchronize_owner_json(stage: Stage, result: StageResult, folder: Path, ctx: JobContext) -> StageResult:
    from guideforge.part4_artifacts import read_json, write_script, write_scene_plan, stage_json, extracted_frames
    from guideforge.script_checks import script_payload, validation_config, check_script
    if stage.name=='script':
        data=read_json(folder/'script.json')
        from guideforge.errors import ValidationFailure
        transcript=stage_json(ctx,'transcribe','transcript')
        meta=stage_json(ctx,'ingest','meta')
        warnings=[]
        mode=data.get('mode','generated')
        if mode=='owner_script':
            from guideforge.inputs import owner_text
            from guideforge.owner_checks import check_owner_script
            problems,warnings=check_owner_script(data,owner_text(ctx.job_dir),ctx.config)
        else:
            from guideforge.car_evidence import narration_settings
            problems=check_script(data,stage_json(ctx,'research_factcheck','claims'),' '.join(segment['text'] for segment in transcript['segments']),meta.get('description') or '',validation_config(ctx.config,data.get('fake',False)),narration_policy=narration_settings(ctx.style,stage_json(ctx,'understand','json')))
        if problems: raise ValidationFailure(problems)
        return write_script(folder,script_payload(data),ctx.config.script.words_per_second,fake=data.get('fake',False),mode=mode,warnings=warnings)
    if stage.name=='scene_plan':
        from guideforge.motion_vocab import load_vocab
        from guideforge.scene_checks import check_scene_plan
        from guideforge.errors import ValidationFailure
        data=read_json(folder/'scene_plan.json')
        understanding=stage_json(ctx,'understand','json')
        frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'))
        from guideforge.car_guide import policy,enforce_plan
        guide=policy(ctx.style)
        if guide:data=enforce_plan(data,frames,guide)
        enriched,problems,warnings=check_scene_plan(data,stage_json(ctx,'script','json'),validation_config(ctx.config,data.get('fake',False)),load_vocab(ctx.root),{frame['id'] for frame in frames},allow_reference_reuse=bool(guide))
        if problems: raise ValidationFailure(problems)
        warnings=list(dict.fromkeys([*(warning for warning in result.warnings if warning.startswith(('Clipped camera intensity','Map coverage incomplete'))), *warnings]))
        return write_scene_plan(folder,enriched,warnings,fake=data.get('fake',False))
    return result


def run_job(job_id: str, from_stage: str | None = None, only_stage: str | None = None, up_to: str | None = None, *, config: Config | None = None, root: Path | None = None, dry_run: bool = False, model: str | None = None, model_for: dict[str,str] | None = None, stages: list[Stage] | None = None, render_scale: float = 1.0, force_stages: set[str] | None = None, force_publish: bool = False, progress: Any = None) -> str:
    root = root or repo_root()
    data = ensure_data(config or get_config(),root)
    ordered = stages if stages is not None else get_stages()
    names = [s.name for s in ordered]
    for name in [from_stage,only_stage,up_to]:
        if name is not None and name not in names:
            raise GuideForgeError(f"Unknown stage '{name}'. Available: {', '.join(names)}")
    with pipeline_lock(data),scope(config or get_config(),root,job_id):
        db = connect(data / "guideforge.db")
        logger = None
        try:
            migrate(db)
            job = get_job(db,job_id)
            if job['status'] == 'cancelled':
                return 'cancelled'
            snapshot=json.loads(job['config_snapshot_json'])
            cfg = Config.model_validate(snapshot)
            if 'sample_rate' not in snapshot['tts'] and cfg.llm.provider!='fake' and cfg.providers.tts=='fake':
                # Part 4 had no real voice stage; adopt the newly configured provider for that placeholder only.
                current=config or get_config()
                cfg.providers.tts=current.providers.tts
                cfg.tts=type(cfg.tts).model_validate({**current.tts.model_dump(),**snapshot['tts']})
            if 'images' not in snapshot:
                current=config or get_config()
                cfg.images=current.images.model_copy(deep=True)
                cfg.providers.image=current.providers.image if cfg.llm.provider!='fake' else cfg.providers.image
                cfg.providers.depth='fake' if cfg.providers.image=='fake' else current.providers.depth
                cfg.music=current.music.model_copy(deep=True)
                cfg.sfx=current.sfx.model_copy(deep=True)
                cfg.limits.max_images_per_day=current.limits.max_images_per_day
            if 'render' not in snapshot:
                cfg.render=(config or get_config()).render.model_copy(deep=True)
            cfg.publish=(config or get_config()).publish.model_copy(deep=True)
            cfg.recovery=(config or get_config()).recovery.model_copy(deep=True)
            cfg.limits.max_uploads_per_day=(config or get_config()).limits.max_uploads_per_day
            if dry_run:
                cfg = dry_config(cfg)
            job_dir = data / "jobs" / job_id
            from guideforge.inputs import owner_text
            if job["source_key"].startswith("script:") and not owner_text(job_dir).strip():
                raise GuideForgeError("A script-only job needs --script-file")
            logger = setup_logging(data,job_dir)
            style,style_hash = load_style(root / "style",cfg.style.active)
            available = registry()
            providers: dict[str,Any] = {}
            for kind,name in {**cfg.providers.model_dump(),"llm":cfg.llm.provider}.items():
                kwargs: dict[str,Any] = {}
                if kind == 'download' and job['source_key'].startswith('file:') and name!='fake':
                    name='localfile'
                if kind == 'tts':
                    kwargs={'config':cfg}
                    if name=='local':kwargs.update(root=root,logger=logger)
                elif kind in {'image','depth'} and name!='fake':
                    from guideforge.core.quota import Quota
                    kwargs={'config':cfg,'root':root,'job_dir':job_dir,'quota':Quota(db,cfg),'logger':logger}
                elif kind == 'publish':
                    kwargs = {"export_dir":data / "exports" / job_id}
                elif kind == 'llm' and name == 'codex_cli':
                    from guideforge.core.quota import Quota
                    kwargs = {"config":cfg,"root":root,"job_dir":job_dir,"quota":Quota(db,cfg)}
                elif (kind,name) in {('download','ytdlp'),('transcribe','faster_whisper')}:
                    kwargs = {"config":cfg,"root":root,"logger":logger}
                elif (kind,name)==('download','localfile'):
                    kwargs = {"config":cfg}
                providers[kind] = available.get_provider(kind,name,**kwargs)
            ctx = JobContext(job_id,job_dir,cfg,style,providers,db,logger,json.loads(job['model_override_json']),model,model_for or {})
            ctx.force_publish=force_publish
            ctx.dry_run=dry_run or (cfg.llm.provider=="fake" and cfg.providers.tts=="fake" and cfg.providers.image=="fake")
            ctx.root = root
            ctx.render_scale = render_scale
            ctx.platform_specs = get_platform_specs(root)
            approved = job['status'] in {'approved','publishing','published'}
            emit(job_id,"job_resumed" if from_stage else "job_started")
            tokens: dict[str,str] = {}
            set_status(db,job_id,"running")
            for stage in ordered:
                from guideforge.activity import current
                current().stage=stage.name
                if progress:progress(stage.order,stage.name)
                if ctx.cancel_requested():
                    return "cancelled"
                selected = (not from_stage or stage.order>=ordered[names.index(from_stage)].order) and (not only_stage or stage.name==only_stage)
                if up_to and stage.order>ordered[names.index(up_to)].order:
                    break
                ctx.style,style_hash=load_style(root/'style',cfg.style.active)
                from guideforge.job_overrides import effective_style
                ctx.style=effective_style(ctx.style,job_dir)
                previous = current_result(db,job_id,stage,job_dir)
                input_hash = stage_input_hash(stage,ctx,tokens)
                if not selected:
                    if previous is None:
                        raise GuideForgeError(f"Stage {stage.name} has no finished version; run its prerequisites first")
                    row,result,folder = previous
                    result=synchronize_owner_json(stage,result,folder,ctx)
                    ctx.results[stage.name],ctx.directories[stage.name] = result,folder
                    tokens[stage.name] = result_token(row,result,folder)
                    continue
                if stage.name == 'publish' and cfg.review.required and not approved:
                    raise ApprovalRequired("Publish requires human approval: run jobs approve first")
                invalidated=bool(db.execute('SELECT 1 FROM kv WHERE key=?',(f'invalidate:{job_id}:{stage.name}',)).fetchone())
                if previous and not invalidated and (db.execute('SELECT 1 FROM kv WHERE key=?',(f'pin:{job_id}:{stage.name}',)).fetchone() or (previous[0]['input_hash']==input_hash and stage.name not in (force_stages or set()))):
                    row,result,folder = previous
                    result=synchronize_owner_json(stage,result,folder,ctx)
                    logger.info("Reusing %s v%s",stage.name,row['version'])
                    activity_progress.finish(job_id,stage.name,"cached",0,row["version"],result.warnings)
                else:
                    # Any changed upstream material revokes approval of the old package.
                    if stage.order < 12:
                        approved = False
                        with db:db.execute("DELETE FROM approvals WHERE job_id=?",(job_id,))
                    maximum = db.execute("SELECT MAX(version) FROM job_stages WHERE job_id=? AND stage=?",(job_id,stage.name)).fetchone()[0] or 0
                    parent = job_dir / f"{stage.order:02}_{stage.name}"
                    disk_versions = [int(p.name[1:]) for p in parent.glob('v*') if p.is_dir() and p.name[1:].isdigit()]
                    version = max([maximum,*disk_versions])+1
                    folder = parent / f"v{version}"
                    folder.mkdir(parents=True)
                    ctx.directories[stage.name] = folder
                    set_status(db,job_id,"publishing" if stage.name=='publish' else "running",stage.name)
                    with db:
                        db.execute("INSERT INTO job_stages(job_id,stage,version,status,input_hash,started_at) VALUES (?,?,?,?,?,?)",(job_id,stage.name,version,'running',input_hash,now()))
                    activity_progress.start(job_id,stage.name,version)
                    stage_started_at=time.monotonic()
                    try:
                        for attempt in range(2):
                            try:
                                if (job['source_key'].startswith('script:') and stage.order<=4) or (job['source_key'].startswith('brief:') and stage.order<=2):
                                    data={'topic':'','game_context':'','claims':[],'key_moments':[],'risk_flags':['none']} if stage.name=='understand' else {}
                                    result=StageResult(status='skipped',data=data)
                                else:
                                    from guideforge.core.gpu import release_gpu_memory
                                    if stage.uses_gpu:
                                        release_gpu_memory()
                                    try:
                                        with heartbeat(job_id,stage.name,stage.name.replace("_"," ")):result = stage.run(ctx)
                                    finally:
                                        if stage.uses_gpu:
                                            release_gpu_memory()
                                break
                            except TransientError as exc:
                                if attempt or isinstance(exc, LLMTransientError):
                                    raise
                                logger.warning("Retrying transient failure in %s",stage.name)
                        if result.status not in {'done','skipped'}:
                            raise ValueError("Invalid StageResult status")
                        for relative in result.files.values():
                            path = Path(relative)
                            if path.is_absolute() or '..' in path.parts or not (folder/path).is_file():
                                raise ValueError("Stage files must exist inside the version directory")
                        if stage.name=='visuals':
                            input_hash=stage_input_hash(stage,ctx,tokens)
                            with db:db.execute('UPDATE job_stages SET input_hash=? WHERE job_id=? AND stage=? AND version=?',(input_hash,job_id,stage.name,version))
                        if stage.name=='qc' and 'render' in ctx.directories:
                            # Auto gain correction changes declared render audio files.
                            render_stage=next(item for item in ordered if item.name=='render')
                            committed=current_result(db,job_id,render_stage,job_dir)
                            if committed:tokens['render']=result_token(*committed)
                            input_hash=stage_input_hash(stage,ctx,tokens)
                            with db:db.execute('UPDATE job_stages SET input_hash=? WHERE job_id=? AND stage=? AND version=?',(input_hash,job_id,stage.name,version))
                        result.contract_version=stage.version
                        atomic_text(folder / 'result.json',json.dumps(asdict(result),indent=2,ensure_ascii=False))
                        # Persist result metadata before the final atomic filesystem commit marker.
                        with db:
                            db.execute("UPDATE job_stages SET status=?,finished_at=?,result_path=? WHERE job_id=? AND stage=? AND version=?",(result.status,now(),(folder/'result.json').relative_to(job_dir).as_posix(),job_id,stage.name,version))
                        atomic_text(folder / '.done',input_hash)
                        activity_progress.finish(job_id,stage.name,'skipped' if result.status=='skipped' else 'done',time.monotonic()-stage_started_at,version,result.warnings)
                        with db:db.execute('DELETE FROM kv WHERE key=?',(f'invalidate:{job_id}:{stage.name}',))
                        row = db.execute("SELECT * FROM job_stages WHERE job_id=? AND stage=? AND version=?",(job_id,stage.name,version)).fetchone()
                    except Exception:
                        error = str(redact(traceback.format_exc()))
                        logger.error("Stage %s failed: %s",stage.name,error)
                        with db:
                            db.execute("UPDATE job_stages SET status='failed',finished_at=?,error=? WHERE job_id=? AND stage=? AND version=?",(now(),error,job_id,stage.name,version))
                        set_status(db,job_id,'failed',stage.name,error)
                        activity_progress.finish(job_id,stage.name,'failed',time.monotonic()-stage_started_at,version,error=str(redact(str(__import__('sys').exception()))))
                        raise
                ctx.results[stage.name],ctx.directories[stage.name] = result,folder
                tokens[stage.name] = result_token(row,result,folder)
                if stage.name=='script':
                    from guideforge.topics import record_topic
                    from guideforge.part4_artifacts import stage_json
                    record_topic(db,stage_json(ctx,'script','json').get('title_idea',''),'job:'+job_id,job['source_url'])
                if stage.name=='qc' and result.data.get('status')=='fail':
                    message=next(check['message'] for check in result.data['checks'] if check['severity']=='error')
                    raise GuideForgeError(message)
                if ctx.cancel_requested():
                    return 'cancelled'
                if stage.name=='review_gate' and cfg.review.required and not approved:
                    set_status(db,job_id,'awaiting_review',stage.name)
                    logger.info("Job %s awaiting_review",job_id)
                    emit(job_id,"job_finished",level="success");emit(job_id,"approval_needed")
                    return 'awaiting_review'
                if only_stage and stage.name==only_stage and stage.name!='publish':
                    break
                if stage.name=='publish':
                    if result.data.get('success_count',1)==0:raise GuideForgeError('All publishing targets failed: '+str(result.data.get('posts',[])))
                    set_status(db,job_id,'published',stage.name)
                    with db:
                        db.execute("INSERT OR IGNORE INTO seen_sources(source_key,url,title,first_seen,meta_json) VALUES (?,?,?,?,?)",(job['source_key'],job['source_url'],'',now(),'{}'))
                        db.execute("UPDATE ideas SET status='used' WHERE job_id=?",(job_id,))
                    return 'published'
            status = 'approved' if approved else 'queued'
            set_status(db,job_id,status)
            return status
        except Exception as exc:
            if 'ctx' in locals() and 'stage' in locals():
                from guideforge.core.recovery import schedule_recovery
                try:
                    if schedule_recovery(ctx,stage,exc):return 'queued'
                except Exception as repair_error:
                    if logger:logger.error('Automatic recovery could not continue: %s',redact(str(repair_error)))
            emit(job_id,"job_failed",level="error",data={"reason":str(redact(str(exc)))})
            # Covers prerequisite/provider/config failures outside a stage body too.
            try:
                set_status(db,job_id,'failed',error=str(redact(str(exc))))
            except Exception:
                pass
            raise
        finally:
            db.close()
            if logger is not None:
                for handler in logger.handlers[:]:
                    logger.removeHandler(handler)
                    handler.close()


def stage_input_hash(stage: Stage, ctx: JobContext, tokens: dict[str,str]) -> str:
    cfg,root,job_dir=ctx.config,ctx.root,ctx.job_dir
    base_style,style_hash=load_style(root/"style",cfg.style.active)
    if stage.name in {'voice','visuals','render'}:
        from guideforge.core.hashing import digest as style_digest
        style_hash=style_digest({key:value for key,value in base_style.items() if key!='topic.json'})
    override_file=job_dir/'job_overrides.json'
    feedback=job_dir/'redo'/f'{stage.name}.txt'
    relevant: dict[str,Any] = {'owner_feedback':feedback.read_text(encoding='utf-8') if feedback.is_file() else ''}
    if override_file.exists():
        values=json.loads(override_file.read_text(encoding='utf-8'));keys={'voice':('voice','rate','pitch'),'visuals':('bg',),'render':('font_heading','font_body','music')}
        selected={key:values[key] for key in keys.get(stage.name,()) if key in values}
        if selected:relevant['job_overrides']=selected
    for key in stage.config_keys:
        value: Any = cfg.model_dump()
        for part in key.split('.'):
            value = value[part]
        relevant[key] = value
    from guideforge.job_instructions import SUBJECT_STAGES, job_instruction
    source_key=get_job(ctx.db,ctx.job_id)['source_key']
    if stage.name in SUBJECT_STAGES and not (source_key.startswith('script:') and stage.order<=4):
        note=job_instruction(job_dir)
        if note:
            relevant['user_instruction']=note
            relevant['instruction_style']=digest({key:ctx.style[key] for key in ('topic.json','style_guide.md','visual.json','voice.json','feedback_rules.md','pronunciation.json') if key in ctx.style})
    if stage.name == 'understand':
        relevant['prompt_files'] = [(root/'prompts'/p).read_text(encoding='utf-8') for p in ('common.md','understand.md')]
        from guideforge.schemas import load_schema
        relevant['schema'] = load_schema('understand')
        relevant['topic']=ctx.style.get('topic.json',{})
        from guideforge.car_guide import policy
        guide=policy(ctx.style)
        relevant['guide']={key:value for key,value in guide.items() if key.startswith(('analysis_','map_scan_')) or key=='enabled'}
        if guide:relevant['car_recipe']={key:ctx.style.get(key,'') for key in ('style_guide.md','feedback_rules.md')}
    if stage.name=='research_factcheck' and ctx.style.get('visual.json',{}).get('guide',{}).get('enabled'):
        relevant['car_recipe']={key:ctx.style.get(key,'') for key in ('style_guide.md','feedback_rules.md')}
    if stage.name in {'research_factcheck','script','scene_plan'}:
        from guideforge.part4_artifacts import owner_inputs
        from guideforge.schemas import load_schema
        from guideforge.inputs import owner_text
        owner=owner_text(job_dir)
        task='factcheck' if stage.name=='research_factcheck' else 'script_owner' if stage.name=='script' and owner.strip() else stage.name
        relevant['prompt_files']=[(root/'prompts'/p).read_text(encoding='utf-8') for p in ('common.md',f'{task}.md')]
        if stage.name=='scene_plan':
            from guideforge.motion_vocab import load_vocab, build_scene_plan_schema
            relevant['schema']=build_scene_plan_schema(load_vocab(root))
        else:
            relevant['schema']=load_schema('script' if task=='script_owner' else task)
        if stage.name in {'script','scene_plan'}:
            relevant['owner_inputs']=owner_inputs(job_dir,stage.name)
            relevant['owner_script']=owner
        elif stage.name=='research_factcheck':
            relevant['owner_script_present']=bool(owner.strip())
    if stage.name in {'voice','visuals'}:
        extra=job_dir/('voice_override.json' if stage.name=='voice' else 'rerolls.json')
        relevant['job_override']=extra.read_text(encoding='utf-8') if extra.exists() else ''
    if stage.name == 'visuals':
        from guideforge.assets import inventory_hash
        relevant['assets']=inventory_hash(root)
        from guideforge.owner_media import media_fingerprint
        relevant['owner_media']=media_fingerprint(job_dir)
        relevant['image_prompt']=(root/'prompts/image_gen.md').read_text(encoding='utf-8')
    if stage.name == 'render':
        audio_override=job_dir/'audio_override.json'
        relevant['audio_override']=audio_override.read_text(encoding='utf-8') if audio_override.exists() else ''
        relevant['render_scale']=ctx.render_scale
        from guideforge.fonts import resolve_font
        relevant['font_files']={role:hashlib.sha256(resolve_font(role,ctx.style['visual.json'],root=root).read_bytes()).hexdigest() for role in ('heading','body')}
        render_source=root/'remotion/src'
        relevant['motion_source']=[hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(render_source.rglob('*')) if p.is_file()] if render_source.exists() else []
        lock=root/'remotion/package-lock.json'
        relevant['package_lock']=hashlib.sha256(lock.read_bytes()).hexdigest() if lock.is_file() else None
    if stage.name == 'packaging':
        relevant['platform_specs'] = ctx.platform_specs
        from guideforge.part4_artifacts import owner_inputs
        relevant['owner_inputs']=owner_inputs(job_dir,'packaging')
        relevant['prompt']=(root/'prompts/packaging.md').read_text(encoding='utf-8')
        edits=job_dir/'owner_edits.json'
        relevant['owner_edits']=edits.read_text(encoding='utf-8') if edits.exists() else ''
    if stage.name=='publish':
        approval=ctx.db.execute('SELECT targets_json,approved_at FROM approvals WHERE job_id=?',(ctx.job_id,)).fetchone()
        relevant['approval']=json.loads(approval['targets_json']) if approval else None
    if stage.uses_llm:
        relevant['model_overrides'] = {"stored":ctx.model_overrides,"all":ctx.cli_model,"tasks":ctx.cli_models}
    return digest({"stage":stage.name,"version":stage.version,"config":relevant,"style":style_hash if stage.uses_style else None,"reads":{n:tokens.get(n) for n in stage.reads},"source":get_job(ctx.db,ctx.job_id)['source_key']})
