"""Revalidate owner-editable JSON artifacts and synchronize spoken text."""
from contextlib import closing
from pathlib import Path
from rich.console import Console
from guideforge.config import Config
from guideforge.core.pipeline import current_result
from guideforge.core.registry import get_stages
from guideforge.db.connection import connect
from guideforge.db.repo import get_job
from guideforge.errors import GuideForgeError
from guideforge.motion_vocab import load_vocab
from guideforge.part4_artifacts import read_json, extracted_frames, write_script, write_scene_plan
from guideforge.paths import ensure_data,repo_root
from guideforge.scene_checks import check_scene_plan
from guideforge.script_checks import check_script, script_payload, validation_config


def inspect_script(job_id: str, config: Config, console: Console, *, root: Path | None = None) -> int:
    data=ensure_data(config,root)
    with closing(connect(data/'guideforge.db')) as db:
        job=get_job(db,job_id)
        cfg=Config.model_validate_json(job['config_snapshot_json'])
        job_dir=data/'jobs'/job_id
        stages={stage.name:stage for stage in get_stages()}
        def current(name: str) -> tuple:
            result=current_result(db,job_id,stages[name],job_dir,require_files=False)
            if result is None: raise GuideForgeError(f'No finished {name} stage for {job_id}')
            return result
        _,_,script_dir=current('script')
        _,scene_result,scene_dir=current('scene_plan')
        _,under_result,under_dir=current('understand')
        _,_,fact_dir=current('research_factcheck')
        _,_,ingest_dir=current('ingest')
        _,_,transcribe_dir=current('transcribe')
        script=read_json(script_dir/'script.json')
        plan=read_json(scene_dir/'scene_plan.json')
        effective=validation_config(cfg,script.get('fake',False))
        transcript=read_json(transcribe_dir/'transcript.json') if (transcribe_dir/'transcript.json').exists() else {'segments':[]}
        meta=read_json(ingest_dir/'meta.json') if (ingest_dir/'meta.json').exists() else {'description':''}
        mode=script.get('mode','generated')
        if mode=='owner_script':
            from guideforge.inputs import owner_text
            from guideforge.owner_checks import check_owner_script
            problems,owner_warnings=check_owner_script(script,owner_text(job_dir),cfg)
        else:
            from guideforge.core.hashing import load_style
            selected_style,_=load_style((root or repo_root())/'style',cfg.style.active)
            problems=check_script(script,read_json(fact_dir/'claims_usable.json'),' '.join(s['text'] for s in transcript['segments']),meta.get('description') or '',effective,narration_policy=selected_style.get('visual.json',{}).get('guide',{}))
            owner_warnings=[]
        understanding=read_json(under_dir/'understand.json') if (under_dir/'understand.json').exists() else under_result.data
        frames=extracted_frames(understanding,under_dir,under_result)
        from guideforge.car_guide import policy
        from guideforge.core.hashing import load_style
        style,_=load_style((root or repo_root())/'style',cfg.style.active)
        enriched,scene_problems,warnings=check_scene_plan(plan,script,effective,load_vocab(root),{frame['id'] for frame in frames},allow_reference_reuse=bool(policy(style)))
        warnings=list(dict.fromkeys([*(warning for warning in scene_result.warnings if warning.startswith('Clipped camera intensity')), *warnings]))
        problems.extend(scene_problems)
        for problem in problems: console.print('FAIL: '+problem)
        for warning in warnings+owner_warnings: console.print('WARN: '+warning)
        if problems: return 1
        write_script(script_dir,script_payload(script),effective.script.words_per_second,fake=script.get('fake',False),mode=mode,warnings=owner_warnings)
        write_scene_plan(scene_dir,enriched,warnings,fake=plan.get('fake',False))
        console.print('PASS')
        return 0
