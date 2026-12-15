"""Persistent draft overrides and attachments, reusable outside Telegram."""
import json
import shutil
from pathlib import Path
from uuid import uuid4
from typing import Any
from guideforge.bot import drafts
from guideforge.config import Config
from guideforge.paths import ensure_data,sanitize_name
from guideforge.errors import GuideForgeError
from guideforge.owner_media import validate_image,MODES


def draft_inputs(db: Any) -> dict:
    draft=drafts.get_draft(db)
    if draft is None:raise GuideForgeError('Start a draft with /new first')
    value=json.loads(draft['files_json']);return {'media':value,'overrides':{}} if isinstance(value,list) else value


def draft_override(db: Any,**values: Any) -> dict:
    data=draft_inputs(db);allowed={'voice','rate','pitch','bg','music','font_heading','font_body'}
    if set(values)-allowed:raise GuideForgeError('Unknown draft override')
    data['overrides'].update(values);drafts.set_fields(db,files_json=json.dumps(data));return data


def attach_draft_media(db: Any,files: list[Path], *, config: Config,root: Path,mode: str = 'as_is',own: bool = True,origin: str = 'owner') -> dict:
    data=draft_inputs(db)
    if mode not in MODES:raise GuideForgeError('Unknown media mode')
    if mode=='as_is' and not own and config.media.as_is_requires_own_flag:raise GuideForgeError('Source frames must be restyled unless ownership is explicitly asserted')
    if len(data['media'])+len(files)>config.media.max_images_per_job:raise GuideForgeError('Too many draft images')
    for file in files:validate_image(file,config)
    folder=ensure_data(config,root)/'uploads/draft_media';folder.mkdir(exist_ok=True)
    for source in files:
        file=folder/(uuid4().hex+'-'+sanitize_name(source.name));shutil.copyfile(source,file)
        data['media'].append({'file':str(file),'mode':mode,'own':own,'origin':origin,'scene':None})
    drafts.set_fields(db,files_json=json.dumps(data));return data


def edit_draft_media(db: Any,operation: str,index: int,value: str = '') -> dict:
    data=draft_inputs(db)
    if not 1<=index<=len(data['media']):raise GuideForgeError('No image with that number')
    row=data['media'][index-1]
    if operation=='remove':data['media'].pop(index-1)
    elif operation=='mode':
        if value not in MODES:raise GuideForgeError('Unknown media mode')
        if value=='as_is' and not row['own']:raise GuideForgeError('Third-party frames cannot be used as_is without an ownership assertion on the job')
        row['mode']=value
    elif operation=='scene':row['scene']=value
    else:raise GuideForgeError('Use remove, mode or scene')
    drafts.set_fields(db,files_json=json.dumps(data));return data


def draft_frames(db: Any,video: Path, *, config: Config,root: Path,count: int | None = None) -> dict:
    from guideforge.video_frames import extract_video_frames
    draft_inputs(db);folder=ensure_data(config,root)/'uploads'/('draft_frames_'+uuid4().hex)
    result=extract_video_frames(video,folder,config=config,count=count)
    data=attach_draft_media(db,[folder/r['file'] for r in result['frames']],config=config,root=root,mode='restyle',own=False,origin='frame')
    return {**data,'warnings':result['warnings'],'sheet':result['sheet']}


def carry_draft_media(db: Any,job_id: str, *, config: Config,root: Path) -> list[dict]:
    from guideforge.owner_media import add_media
    data=draft_inputs(db);rows=[]
    for media in data['media']:rows=add_media(job_id,[Path(media['file'])],mode=media['mode'],own=media['own'],origin=media['origin'],scene=media.get('scene'),config=config,root=root)
    return rows
