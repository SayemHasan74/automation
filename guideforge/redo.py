"""Owner-directed changes; all execution returns through the single pipeline."""
import json
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any,Callable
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
        from guideforge.car_guide import policy,enforce_plan
        guide=policy(ctx.style)
        def validate(scene: dict) -> list[str]:
            errors=[]
            if scene.get('id')!=selected['id']:errors.append('Scene id must remain identical')
            if scene.get('beat_ids')!=selected['beat_ids']:errors.append('Scene beat_ids must remain identical')
            plan=deepcopy(payload);plan['scenes']=[scene if item['id']==scene_id else item for item in plan['scenes']]
            _,problems,_=check_scene_plan(plan,script,validation_config(ctx.config,original.get('fake',False)),vocab,frame_ids,allow_reference_reuse=bool(guide))
            return errors+problems
        style=ctx.style['visual.json'];image_style=style.get('image_style',{})
        prompt=render_prompt('scene_patch',ctx,scene_id=scene_id,scene_json=json.dumps(selected),vocab_json=json.dumps(vocab),image_style_look=image_style.get('look',''),image_style_avoid=image_style.get('avoid',''),instruction=wrap_untrusted('scene instruction',instruction))
        if ctx.config.llm.provider=='fake':
            from guideforge.fixtures import scene_patch
            replacement=scene_patch(selected,vocab);problems=validate(replacement)
            if problems:raise ValidationFailure(problems)
        else:replacement=draft_with_repair(ctx,'scene_plan',prompt,schema,validate)
        payload['scenes']=[replacement if scene['id']==scene_id else scene for scene in payload['scenes']]
        if guide:payload=enforce_plan(payload,frames,guide)
        plan,errors,warnings=check_scene_plan(payload,script,validation_config(ctx.config,original.get('fake',False)),vocab,frame_ids,allow_reference_reuse=bool(guide))
        if errors:raise ValidationFailure(errors)
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary);result=write_scene_plan(folder,plan,warnings,fake=original.get('fake',False))
            return write_patched_version(job_id,'scene_plan',result,{relative:folder/relative for relative in result.files.values()},instruction,config=config,root=root)


def invalidate_from(job_id: str,stage: str, *, config: Config | None = None,root: Path | None = None,queue: bool = True) -> list[str]:
    from guideforge.core.registry import get_stages
    stages=get_stages();index=next((i for i,item in enumerate(stages) if item.name==stage),None)
    if index is None:raise GuideForgeError('Unknown stage')
    with open_job(job_id,config=config,root=root) as ctx:
        names=[item.name for item in stages[index:]]
        with ctx.db:
            for name in names:
                ctx.db.execute('INSERT OR REPLACE INTO kv(key,value) VALUES (?,?)',(f'invalidate:{job_id}:{name}','1'))
                ctx.db.execute('DELETE FROM kv WHERE key=?',(f'pin:{job_id}:{name}',))
            ctx.db.execute('DELETE FROM approvals WHERE job_id=?',(job_id,))
        if queue:set_status(ctx.db,job_id,'queued')
        return names


def apply_feedback(job_id: str,feedback_text: str,source: str = 'cli', *, through: str | None = None,config: Config | None = None,root: Path | None = None,explain: bool = False,on_explain: Callable[[dict],None] | None = None) -> dict[str,Any]:
    from guideforge.redo_router import route_feedback
    route=route_feedback(feedback_text);parsed={'actions':[],'suggested_rules':[]};classifier_error=None
    if any(target not in {'voice','audio'} for target in route['targets']):
        try:
            with open_job(job_id,config=config,root=root) as ctx:parsed=classify_feedback(ctx,feedback_text)
        except Exception as exc:classifier_error=str(exc)
    route=route_feedback(feedback_text,parsed.get('actions',[]));actions=[]
    for target in route['targets']:
        found=next((a for a in parsed.get('actions',[]) if a.get('target')==target),{})
        actions.append({'target':target,'scene_id':'','instruction':feedback_text,'voice_name':found.get('voice_name',''),'voice_rate':found.get('voice_rate','')})
    parsed['actions']=actions
    if on_explain:on_explain(route)
    result=apply_actions(job_id,parsed,feedback_text,source,through=through,config=config,root=root)
    result['routing']=route
    if classifier_error:result['notes'].append('Classifier unavailable; the keyword router was used: '+classifier_error[:160])
    if route['guessed']:result['summary']=route['reason']+'\n'+result['summary']
    if explain:result['summary']='Routing: '+json.dumps(route,ensure_ascii=False)+'\n'+result['summary']
    return result


def _apply_actions(job_id: str, parsed: dict, text: str, source: str = 'cli', *, through: str | None = None, config: Config | None = None, root: Path | None = None, reroll: str | None = None, from_stage: str | None = None) -> dict[str,Any]:
    if source not in {'cli','telegram'}:raise GuideForgeError('Feedback source must be cli or telegram')
    from guideforge.activity import emit
    emit(job_id,'redo_started',data={'summary':text},config=config,root=root)
    before=list_versions(job_id,config=config,root=root);notes=[];old_text={};affected=[]
    with open_job(job_id,config=config,root=root) as snapshot:
        before_folders=dict(snapshot.directories)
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
        for target in ('script','scene_plan','packaging','visuals'):
            if target in instructions:
                path=redo/f'{target}.txt';old_text[target]=path.read_text(encoding='utf-8') if path.exists() else ''
                atomic_text(path,'\n'.join(instructions[target])+'\n');affected.append(target)
        if 'visuals' in targets:
            path=ctx.job_dir/'rerolls.json';rerolls=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            named=[identity for identity in ids if identity.casefold() in text.casefold()]
            for identity in named or ids:rerolls[identity]=rerolls.get(identity,0)+1
            atomic_text(path,json.dumps(rerolls,indent=2))
        if 'audio' in targets:
            from guideforge.redo_router import audio_override
            path=ctx.job_dir/'audio_override.json';saved=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            atomic_text(path,json.dumps(audio_override(text,saved,ctx.config),indent=2));affected.append('render')
            atomic_text(redo/'render.txt',text)
        voice=[a for a in parsed['actions'] if a['target']=='voice']
        if voice:
            path=ctx.job_dir/'voice_override.json';override=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            for action in voice:
                for field,key in [('voice_name','voice'),('voice_rate','rate')]:
                    if action[field]:override[key]=action[field]
            from guideforge.redo_router import voice_override
            from guideforge.stages.s07_voice import voice_settings
            override=voice_override(text,{**voice_settings(ctx.config,ctx.style),**override},ctx.config)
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
        if earliest:
            invalidate_from(job_id,earliest,config=config,root=root)
            run_job(job_id,earliest,up_to=through,config=config,root=root)
    except Exception as exc:error=str(exc)
    after=list_versions(job_id,config=config,root=root);prior={(v['stage'],v['version']) for v in before};created=[v for v in after if (v['stage'],v['version']) not in prior]
    with open_job(job_id,config=config,root=root) as ctx:
        stages=[v['stage'] for v in created];history={'time':now(),'source':source,'text':text,'actions':parsed['actions'],'stages_rerun':list(dict.fromkeys(stages)),'versions_created':created,'previous_feedback':old_text,'notes':notes,'error':error}
        with (ctx.job_dir/'redo/history.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(history,ensure_ascii=False)+'\n')
        render=ctx.results.get('render');final=str(ctx.stage_dir('render')/render.files['video']) if render else None
        qc=ctx.results.get('qc');status=qc.data.get('status') if qc else None
        if not error and through in {'qc','packaging'} and status!='fail':set_status(ctx.db,job_id,'awaiting_review','review_gate')
    from guideforge.changes import write_changes
    changes={}
    with open_job(job_id,config=config,root=root) as latest:
        for name,old in before_folders.items():
            current=latest.directories.get(name)
            if current and current!=old and name in {'script','scene_plan','voice','visuals','render','packaging'}:
                changes[name]=write_changes(old,current,name)
                if name=='script' and any(w.startswith('no_change:') for w in latest.results[name].warnings):
                    changes[name].update(changed=False,summary='Nothing changed: script wording did not exceed the 5 percent threshold.')
                    atomic_text(current/'changes.json',json.dumps(changes[name],indent=2))
                    atomic_text(current/'changes.md',changes[name]['summary']+'\n')
    no_change=not any(value['changed'] for value in changes.values())
    summary={'changes':changes,'no_change':no_change,'understood':parsed['actions'],'changed':list(dict.fromkeys(affected)),'versions_created':[f"{v['stage']} v{v['version']}" for v in created],'final_video':final,'qc_status':status,'suggested_rules':parsed['suggested_rules'],'notes':notes,'error':error}
    summary['summary']='\n'.join([f"Changes: {', '.join(summary['changed']) or 'none'}",f"Versions: {', '.join(summary['versions_created']) or 'none'}",f'Final video: {final}',f'QC: {status}',*notes,*([f'Failed: {error}'] if error else ['Waiting for human review.' if through in {'qc','packaging'} else f'Stopped after {through}.'])])
    if no_change and not error:summary['summary']='Nothing changed because the requested outputs stayed identical (or no matching music is installed). Rephrase, name a scene, or choose redo JOB STAGE.\n'+summary['summary'].replace('Waiting for human review.','No successful change is claimed.')
    details=[value['summary'] for value in changes.values()]
    summary['summary']+='\n'+'\n'.join(details)
    emit(job_id,'redo_changes',data={'summary':summary['summary'],'changes':changes,'suggested_rules':summary['suggested_rules'],'no_change':no_change},config=config,root=root)
    return summary


def redo_job(job_id: str, target: str | None = None, *, feedback: str = '', scene_id: str | None = None, rate: str = '', voice: str = '', reroll: bool = False, from_stage: str | None = None, through: str | None = None, source: str = 'cli', explain: bool = False,on_explain: Callable[[dict],None] | None = None, config: Config | None = None, root: Path | None = None) -> dict:
    if not target and feedback:return apply_feedback(job_id,feedback,source,through=through,config=config,root=root,explain=explain,on_explain=on_explain)
    if not any([target,from_stage]):raise GuideForgeError('Provide feedback, a target, or --from-stage')
    if on_explain and target:on_explain({'targets':[target],'reason':'Explicit stage chosen by owner; no classifier needed.'})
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


def explain_feedback(job_id: str,text: str, *, config: Config | None = None,root: Path | None = None) -> dict:
    """Explain routing before starting work; voice/audio never call a model."""
    from guideforge.redo_router import route_feedback
    route=route_feedback(text);parsed=[]
    if any(target not in {'voice','audio'} for target in route['targets']):
        try:
            with open_job(job_id,config=config,root=root) as ctx:parsed=classify_feedback(ctx,text)['actions']
        except Exception:pass
    return route_feedback(text,parsed)
