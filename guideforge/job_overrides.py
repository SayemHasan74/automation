"""One validated per-job override service shared by CLI, bot and future dashboard."""
import json
from copy import deepcopy
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.paths import ensure_data,repo_root
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import get_job,now
from guideforge.errors import GuideForgeError
from guideforge.platform_utils import atomic_text


def set_job_overrides(job_id: str, *, config: Config | None = None,root: Path | None = None,**overrides: Any) -> dict:
    allowed={'style','model','instruct','voice','rate','pitch','bg','background','music','font_heading','font_body'}
    if set(overrides)-allowed:raise GuideForgeError('Unknown job override: '+', '.join(set(overrides)-allowed))
    root=root or repo_root();config=config or get_config();data=ensure_data(config,root);db=connect(data/'guideforge.db');migrate(db)
    try:
        job=get_job(db,job_id);folder=data/'jobs'/job_id;path=folder/'job_overrides.json';saved=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {};snapshot=json.loads(job['config_snapshot_json']);cfg=Config.model_validate(snapshot)
        proposed={**saved,**{key:value for key,value in overrides.items() if value is not None}}
        if 'background' in proposed:proposed['bg']=proposed.pop('background')
        if proposed.get('bg') and proposed['bg']!='none':
            from guideforge.assets import background_path
            background_path(proposed['bg'],root)
        for field in ('font_heading','font_body'):
            if proposed.get(field):
                from guideforge.fonts import resolve_font
                resolve_font(field.split('_')[1],{'fonts':{field.split('_')[1]:'' if proposed[field]=='default' else proposed[field]}},root=root)
        if proposed.get('music'):
            from guideforge.assets import asset_files
            from guideforge.motion_vocab import load_vocab
            if proposed['music'] not in load_vocab(root)['music_moods'] and proposed['music'] not in {p.name for p in asset_files('music',root)}:raise GuideForgeError('Music must be an installed track or supported mood')
        voice=proposed.get('voice',{})
        voice=dict(voice) if isinstance(voice,dict) else {'voice':voice} if voice else {}
        for key in ('rate','pitch','instruct'):
            if key in proposed:voice[key]=proposed[key]
        if voice:
            import re
            if 'rate' in voice and not re.fullmatch(r'[+-]\d{1,3}%',voice['rate']):raise GuideForgeError('Voice rate must look like -8%')
            if 'pitch' in voice and not re.fullmatch(r'[+-]\d{1,3}Hz',voice['pitch']):raise GuideForgeError('Voice pitch must look like +2Hz')
            old=folder/'voice_override.json';values=json.loads(old.read_text(encoding='utf-8')) if old.exists() else {};values.update(voice);atomic_text(old,json.dumps(values,indent=2))
        meta=json.loads((folder/'job.json').read_text(encoding='utf-8'))
        if 'style' in overrides:
            from guideforge.style_profiles import resolve_style
            script=folder/'owner_script.txt';summary=script.read_text(encoding='utf-8')[:600] if script.exists() else job['source_url']
            choice=resolve_style(cfg,root=root,explicit=overrides['style'],summary=summary,db=db)
            cfg.style.active=choice['name'];meta['style_choice']=choice
            from guideforge.core.hashing import load_style
            meta['style_hash']=load_style(root/'style',cfg.style.active)[1]
        models=json.loads(job['model_override_json'])
        if 'model' in proposed:models['default']=proposed['model']
        with db:db.execute('UPDATE jobs SET config_snapshot_json=?,style_name=?,model_override_json=?,updated_at=? WHERE id=?',(json.dumps(cfg.model_dump()),cfg.style.active,json.dumps(models),now(),job_id))
        atomic_text(path,json.dumps(proposed,indent=2,ensure_ascii=False));meta.update(config=cfg.model_dump(),overrides=proposed,model_overrides=models);atomic_text(folder/'job.json',json.dumps(meta,indent=2,ensure_ascii=False))
        return proposed
    finally:db.close()


def effective_style(style: dict,job_dir: Path) -> dict:
    result=deepcopy(style);path=job_dir/'job_overrides.json';override=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {};visual=result.get('visual.json',{})
    if 'bg' in override:
        value=override['bg'];visual['background']={**visual.get('background',{}),'active':'' if value=='none' else value,'file':'' if value=='none' else value,'mode':'always'}
    for field in ('font_heading','font_body'):
        if field in override:visual.setdefault('fonts',{})[field.split('_')[1]]='' if override[field]=='default' else override[field]
    return result


def use_style(job_id: str,name: str, *, config: Config | None = None,root: Path | None = None) -> dict:
    value=set_job_overrides(job_id,style=name,config=config,root=root)
    from guideforge.redo import invalidate_from
    invalidate_from(job_id,'understand',config=config,root=root)
    return value
