"""Owner edits and guarded editable files; shared by every front door."""
import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any
from guideforge.platform_utils import atomic_text
from guideforge.server.security import safe_path,ServiceError


def edit_file(root: Path,kind: str,name: str,file: str,text: str) -> dict:
    from guideforge.styles import profile_folder
    if kind=='prompt':
        path=safe_path(root/'prompts',name if name.endswith('.md') else name+'.md');contract=json.loads((root/'config/prompt_variables.json').read_text(encoding='utf-8'));required=set(contract[path.name]);found=set(re.findall(r'{{\s*([^{}]+?)\s*}}',text));missing=required-found;unknown=found-required
        if missing or unknown:raise ServiceError('prompt_variables','Missing variables: '+(', '.join(sorted(missing)) or 'none')+'. Unknown variables: '+(', '.join(sorted(unknown)) or 'none')+'.')
    else:
        if file not in {'style_guide.md','visual.json','voice.json','topic.json','pronunciation.json','feedback_rules.md'}:raise ServiceError('style_file','Choose one of the six editable profile files.')
        path=safe_path(profile_folder(root/'style',name),file,must_exist=False)
        if file.endswith('.json'):
            try:value=json.loads(text)
            except ValueError:raise ServiceError('style_json','That file is not valid JSON.')
            if not isinstance(value,dict):raise ServiceError('style_json','Style JSON must be an object.')
            from guideforge.style_validation import validate
            validate(root,file,value)
            if file=='topic.json':
                from guideforge.style_profiles import default_topic
                if set(value)-set(default_topic()):raise ServiceError('style_json','The topic has an unknown field.')
                for key,item in value.items():
                    if not isinstance(item,type(default_topic()[key])):raise ServiceError('style_json','Topic field '+key+' has the wrong type.')
            if file=='voice.json' and any(not isinstance(v,str) for v in value.values()):raise ServiceError('style_json','Voice settings must be text.')
            if file=='visual.json':
                if 'colors' in value and (not isinstance(value['colors'],dict) or any(not isinstance(v,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in value['colors'].values())):raise ServiceError('style_json','Colours must use six-digit hex values.')
    if path.exists():
        from datetime import datetime,timezone
        history=path.parent/'.history';history.mkdir(exist_ok=True);stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f');shutil.copyfile(path,history/(path.name+'.'+stamp))
    atomic_text(path,text);return {'saved':True,'file':path.name}


def edit_job(service: Any,job: str,kind: str,body: dict) -> dict:
    from guideforge.job_runtime import open_job
    from guideforge.part4_artifacts import stage_json,write_script,read_json
    from guideforge.versions import write_patched_version
    from guideforge.redo import invalidate_from
    if kind=='packaging':
        allowed={'title','caption','description','hashtags','keywords','cover_text'};packages=body.get('packages',body)
        if not isinstance(packages,dict) or any(not isinstance(p,dict) or set(p)-allowed for p in packages.values()):raise ServiceError('package_edit','Provide each platform and its editable text fields.')
        with open_job(job,config=service.config,root=service.root) as ctx:
            value=stage_json(ctx,'packaging','json')
            known={p['platform'] for p in value['packages']}
            if set(packages)-known:raise ServiceError('package_edit','Choose a platform already enabled for this job.')
            for platform,changes in packages.items():
                for key,item in changes.items():
                    if not isinstance(item,list if key in {'hashtags','keywords'} else str):raise ServiceError('package_edit','Text fields need text; tags and keywords need lists.')
            atomic_text(ctx.job_dir/'owner_edits.json',json.dumps(packages,indent=2));apply_package_edits(ctx.job_dir,value)
            from guideforge.packaging_checks import paste_text
            from guideforge.core.stage import StageResult
            with tempfile.TemporaryDirectory() as temporary:
                folder=Path(temporary);atomic_text(folder/'packages.json',json.dumps(value,indent=2));files={'json':'packages.json','summary':'packaging.md'}
                for package in value['packages']:
                    file='post_'+package['platform']+'.txt';atomic_text(folder/file,paste_text(package));files[package['platform']]=file
                atomic_text(folder/'packaging.md','# Owner-edited packaging\n\n'+'\n\n'.join(paste_text(p) for p in value['packages']))
                result=StageResult(data=value,files=files)
                write_patched_version(job,'packaging',result,{name:folder/name for name in files.values()},'Owner edited posting texts',config=service.config,root=service.root,queue=False)
        invalidate_from(job,'review_gate',config=service.config,root=service.root,queue=False)
        return {'saved':True,'packages':value['packages']}
    with open_job(job,config=service.config,root=service.root) as ctx:
        raw=stage_json(ctx,'script','json');raw.update({key:value for key,value in body.items() if key in {'beats','title_idea','hook_alternatives'}})
        from guideforge.script_checks import check_script,script_payload,validation_config
        errors=check_script(raw,stage_json(ctx,'research_factcheck','claims'),' '.join(s['text'] for s in stage_json(ctx,'transcribe','transcript')['segments']),'',validation_config(ctx.config,raw.get('fake',False)),narration_policy=ctx.style.get('visual.json',{}).get('guide',{}))
        if errors:raise ServiceError('script_validation',' '.join(errors))
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary);result=write_script(folder,script_payload(raw),ctx.config.script.words_per_second,fake=raw.get('fake',False),mode=raw.get('mode','generated'));write_patched_version(job,'script',result,{name:folder/name for name in result.files.values()},'Owner edited script beats',config=service.config,root=service.root,queue=False)
    invalidate_from(job,'scene_plan',config=service.config,root=service.root,queue=False);return {'saved':True}


def apply_package_edits(job_dir: Path,value: dict) -> None:
    file=job_dir/'owner_edits.json'
    if file.exists():
        edits=json.loads(file.read_text(encoding='utf-8'))
        for package in value['packages']:package.update(edits.get(package['platform'],{}))


def scene_action(service: Any,job: str,scene: str,action: str,body: dict) -> dict:
    from guideforge.job_runtime import open_job
    from guideforge.part4_artifacts import stage_json,write_scene_plan
    from guideforge.versions import write_patched_version
    from guideforge.redo import redo_job,invalidate_from
    if action=='regenerate':return redo_job(job,'scene',scene_id=scene,reroll=True,through='packaging',config=service.config,root=service.root)
    if action=='use-image':return {'media':service.media_add(job,{**body,'scene':scene})}
    if action=='prompt':
        with open_job(job,config=service.config,root=service.root) as ctx:
            raw=stage_json(ctx,'scene_plan','json');selected=next((s for s in raw['scenes'] if s['id']==scene),None)
            if selected is None:raise ServiceError('scene','That scene was not found.',404)
            if not isinstance(body.get('prompt'),str) or not body['prompt'].strip():raise ServiceError('scene_prompt','Write an image prompt.')
            selected['visual']['image_prompt']=body['prompt']
            with tempfile.TemporaryDirectory() as temporary:
                folder=Path(temporary);result=write_scene_plan(folder,raw,[],fake=raw.get('fake',False));write_patched_version(job,'scene_plan',result,{name:folder/name for name in result.files.values()},'Owner edited image prompt',config=service.config,root=service.root,queue=False)
        invalidate_from(job,'visuals',config=service.config,root=service.root,queue=False);return {'saved':True}
    from guideforge.motion_cli import preview_context
    from guideforge.render_manifest import build_manifest
    from guideforge.render import render_still,render_video
    from uuid import uuid4
    folder=service.job_dir(job)/'previews'/uuid4().hex;folder.mkdir(parents=True);ctx=preview_context(job,service.config,service.root,folder)
    try:
        manifest=build_manifest(ctx);selected=next((s for s in manifest['scenes'] if s['id']==scene),None)
        if selected is None:raise ServiceError('scene','That scene was not found.',404)
        out=folder/('preview.mp4' if body.get('clip') else 'preview.jpg');path=folder/'render_manifest.json'
        if body.get('clip'):render_video(path,folder/'public',out,.5,frames=(selected['start_f'],min(selected['end_f']-1,selected['start_f']+5*manifest['fps']-1)),config=ctx.config,root=ctx.root)
        else:render_still(path,folder/'public',out,(selected['start_f']+selected['end_f'])//2,.5,config=ctx.config,root=ctx.root)
        return {'url':f'/api/jobs/{job}/files/'+out.relative_to(service.job_dir(job)).as_posix()}
    finally:ctx.db.close()
