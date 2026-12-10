"""Owner-directed changes; all execution returns through the single pipeline."""
import json
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.paths import ensure_data,repo_root
from guideforge.locking import pipeline_lock
from guideforge.core.pipeline import run_job
from guideforge.db.repo import now,set_status
from guideforge.errors import GuideForgeError,ValidationFailure
from guideforge.feedback import classify_feedback,validate_actions
from guideforge.job_runtime import open_job
from guideforge.motion_vocab import load_vocab,build_scene_plan_schema
from guideforge.part4_artifacts import stage_json,draft_with_repair,write_scene_plan,extracted_frames
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt,wrap_untrusted
from guideforge.scene_checks import check_scene_plan,scene_payload
from guideforge.script_checks import validation_config
from guideforge.versions import write_patched_version,list_versions


def patch_scene_plan(job_id: str, scene_id: str, instruction: str, *, config: Config | None = None, root: Path | None = None) -> Path:
    with open_job(job_id,config=config,root=root) as ctx:
        original=stage_json(ctx,'scene_plan','json');payload=scene_payload(original)
        selected=next((s for s in payload['scenes'] if s['id']==scene_id),None)
        if selected is None:raise GuideForgeError('Scene id does not exist')
        vocab=load_vocab(ctx.root);schema=build_scene_plan_schema(vocab)['properties']['scenes']['items']
        script=stage_json(ctx,'script','json');understanding=stage_json(ctx,'understand','json')
        frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'));frame_ids={frame['id'] for frame in frames}
        def validate(scene: dict) -> list[str]:
            errors=[]
            if scene.get('id')!=selected['id']:errors.append('Scene id must remain identical')
            if scene.get('beat_ids')!=selected['beat_ids']:errors.append('Scene beat_ids must remain identical')
            plan=deepcopy(payload);plan['scenes']=[scene if item['id']==scene_id else item for item in plan['scenes']]
            _,problems,_=check_scene_plan(plan,script,validation_config(ctx.config,original.get('fake',False)),vocab,frame_ids)
            return errors+problems
        style=ctx.style['visual.json'];image_style=style.get('image_style',{})
        prompt=render_prompt('scene_patch',ctx,scene_id=scene_id,scene_json=json.dumps(selected),vocab_json=json.dumps(vocab),image_style_look=image_style.get('look',''),image_style_avoid=image_style.get('avoid',''),instruction=wrap_untrusted('scene instruction',instruction))
        if ctx.config.llm.provider=='fake':
            from guideforge.fixtures import scene_patch
            replacement=scene_patch(selected,vocab);problems=validate(replacement)
            if problems:raise ValidationFailure(problems)
        else:replacement=draft_with_repair(ctx,'scene_plan',prompt,schema,validate)
        payload['scenes']=[replacement if scene['id']==scene_id else scene for scene in payload['scenes']]
        plan,errors,warnings=check_scene_plan(payload,script,validation_config(ctx.config,original.get('fake',False)),vocab,frame_ids)
        if errors:raise ValidationFailure(errors)
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary);result=write_scene_plan(folder,plan,warnings,fake=original.get('fake',False))
            return write_patched_version(job_id,'scene_plan',result,{relative:folder/relative for relative in result.files.values()},instruction,config=config,root=root)


def apply_feedback(job_id: str, feedback_text: str, source: str = 'cli', *, through: str | None = None, config: Config | None = None, root: Path | None = None) -> dict[str,Any]:
    try:
        with open_job(job_id,config=config,root=root) as ctx:parsed=classify_feedback(ctx,feedback_text)
    except Exception as exc:
        record_failure(job_id,feedback_text,source,exc,config=config,root=root)
        raise
    return apply_actions(job_id,parsed,feedback_text,source,through=through,config=config,root=root)


def _apply_actions(job_id: str, parsed: dict, text: str, source: str = 'cli', *, through: str | None = None, config: Config | None = None, root: Path | None = None, reroll: str | None = None, from_stage: str | None = None) -> dict[str,Any]:
    if source not in {'cli','telegram'}:raise GuideForgeError('Feedback source must be cli or telegram')
    before=list_versions(job_id,config=config,root=root);notes=[];old_text={};affected=[]
    with pipeline_lock(ensure_data(config or get_config(),root or repo_root())), open_job(job_id,config=config,root=root) as ctx:
        plan=stage_json(ctx,'scene_plan','json');ids={s['id'] for s in plan['scenes']}
        errors=validate_actions(parsed,ids,ctx.config)
        if errors:raise ValidationFailure(errors)
        through=through or ctx.config.redo.through
        if through not in {'script','scene_plan','voice','visuals','render','qc','packaging'}:raise GuideForgeError('Redo through must be script, scene_plan, voice, visuals, render or qc')
        redo=ctx.job_dir/'redo';redo.mkdir(exist_ok=True)
        targets={action['target'] for action in parsed['actions']}
        instructions={target:[a['instruction'] for a in parsed['actions'] if a['target']==target] for target in targets}
        if 'script' in targets and 'scene' in targets:
            instructions.setdefault('scene_plan',[]).extend(instructions['scene']);notes.append('Scene patches deferred: the new script will create a new plan using those instructions.')
        elif 'scene_plan' in targets and 'scene' in targets:
            instructions['scene_plan'].extend(instructions['scene']);notes.append('Scene instructions included in the overall plan regeneration.')
        for target in ('script','scene_plan','packaging'):
            if target in instructions:
                path=redo/f'{target}.txt';old_text[target]=path.read_text(encoding='utf-8') if path.exists() else ''
                atomic_text(path,'\n'.join(instructions[target])+'\n');affected.append(target)
        voice=[a for a in parsed['actions'] if a['target']=='voice']
        if voice:
            path=ctx.job_dir/'voice_override.json';override=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            for action in voice:
                for field,key in [('voice_name','voice'),('voice_rate','rate')]:
                    if action[field]:override[key]=action[field]
            atomic_text(path,json.dumps(override,indent=2));affected.append('voice')
        if reroll:
            if reroll not in ids:raise GuideForgeError('Reroll scene id does not exist')
            path=ctx.job_dir/'rerolls.json';values=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {};values[reroll]=values.get(reroll,0)+1
            atomic_text(path,json.dumps(values,indent=2));affected.append('visuals')
        # A modified video always requires fresh human review.
        set_status(ctx.db,job_id,'queued')
    if 'script' not in targets and 'scene_plan' not in targets:
        for action in parsed['actions']:
            if action['target']=='scene':
                patch_scene_plan(job_id,action['scene_id'],action['instruction'],config=config,root=root);affected.append('visuals')
    if from_stage:affected.append(from_stage)
    order={'ingest':1,'transcribe':2,'understand':3,'research_factcheck':4,'script':5,'scene_plan':6,'voice':7,'visuals':8,'render':9,'qc':10,'packaging':11}
    if any(stage not in order for stage in affected):raise GuideForgeError('Unknown redo stage')
    earliest=min(affected,key=order.get) if affected else None
    if earliest=='packaging' and through=='qc':through='packaging'
    if earliest and order[earliest]>order[through]:raise GuideForgeError('Redo through ends before its first affected stage')
    error=None
    try:
        if earliest:run_job(job_id,earliest,up_to=through,force_stages={earliest},config=config,root=root)
    except Exception as exc:error=str(exc)
    after=list_versions(job_id,config=config,root=root);prior={(v['stage'],v['version']) for v in before};created=[v for v in after if (v['stage'],v['version']) not in prior]
    with open_job(job_id,config=config,root=root) as ctx:
        stages=[v['stage'] for v in created];history={'time':now(),'source':source,'text':text,'actions':parsed['actions'],'stages_rerun':list(dict.fromkeys(stages)),'versions_created':created,'previous_feedback':old_text,'notes':notes,'error':error}
        with (ctx.job_dir/'redo/history.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(history,ensure_ascii=False)+'\n')
        render=ctx.results.get('render');final=str(ctx.stage_dir('render')/render.files['video']) if render else None
        qc=ctx.results.get('qc');status=qc.data.get('status') if qc else None
        if not error and through in {'qc','packaging'} and status!='fail':set_status(ctx.db,job_id,'awaiting_review','review_gate')
    summary={'understood':parsed['actions'],'changed':list(dict.fromkeys(affected)),'versions_created':[f"{v['stage']} v{v['version']}" for v in created],'final_video':final,'qc_status':status,'suggested_rules':parsed['suggested_rules'],'notes':notes,'error':error}
    summary['summary']='\n'.join([f"Changes: {', '.join(summary['changed']) or 'none'}",f"Versions: {', '.join(summary['versions_created']) or 'none'}",f'Final video: {final}',f'QC: {status}',*notes,*([f'Failed: {error}'] if error else ['Waiting for human review.' if through in {'qc','packaging'} else f'Stopped after {through}.'])])
    return summary


def redo_job(job_id: str, target: str | None = None, *, feedback: str = '', scene_id: str | None = None, rate: str = '', voice: str = '', reroll: bool = False, from_stage: str | None = None, through: str | None = None, source: str = 'cli', config: Config | None = None, root: Path | None = None) -> dict:
    if not target and feedback:return apply_feedback(job_id,feedback,source,through=through,config=config,root=root)
    if not any([target,from_stage]):raise GuideForgeError('Provide feedback, a target, or --from-stage')
    actions=[] if reroll or from_stage else [{'target':target,'scene_id':scene_id or '','instruction':feedback or 'Apply the requested voice settings.','voice_name':voice,'voice_rate':rate}]
    return apply_actions(job_id,{'actions':actions,'suggested_rules':[]},feedback or ('Reroll '+str(scene_id) if reroll else 'Redo '+str(target or from_stage)),source,through=through,config=config,root=root,reroll=scene_id if reroll else None,from_stage=from_stage)


def record_failure(job_id: str, text: str, source: str, error: Exception, *, config: Config | None = None, root: Path | None = None) -> None:
    with open_job(job_id,config=config,root=root) as ctx:
        folder=ctx.job_dir/'redo';folder.mkdir(exist_ok=True)
        with (folder/'history.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps({'time':now(),'source':source,'text':text,'actions':[],'stages_rerun':[],'versions_created':[],'error':str(error)},ensure_ascii=False)+'\n')


def apply_actions(job_id: str, parsed: dict, text: str, source: str = 'cli', **options: Any) -> dict[str,Any]:
    try:return _apply_actions(job_id,parsed,text,source,**options)
    except Exception as exc:
        record_failure(job_id,text,source,exc,config=options.get('config'),root=options.get('root'))
        raise
