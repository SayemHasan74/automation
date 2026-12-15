"""Streaming upload validation and opaque IDs; used by server and service."""
import json
from pathlib import Path
from uuid import uuid4
from typing import Any
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.server.security import ServiceError,safe_path


def extensions(purpose: str) -> set[str]:
    groups={'video':{'.mp4','.mov','.webm','.mkv'},'image':{'.png','.jpg','.jpeg','.webp'},'script':{'.txt'},'font':{'.ttf','.otf','.woff','.woff2'},'audio':{'.mp3','.wav','.m4a','.aac','.ogg','.flac'}}
    if purpose not in groups:raise ServiceError('upload_purpose','Choose video, image, script, font or audio.')
    return groups[purpose]


async def save_upload(upload: Any,purpose: str,folder: Path,max_mb: float) -> dict:
    name=sanitize_name(Path(upload.filename or 'upload').name)
    if Path(name).suffix.lower() not in extensions(purpose):raise ServiceError('upload_type','That file type is not allowed for '+purpose+'.',415)
    identity=uuid4().hex;directory=folder/identity;directory.mkdir(parents=True);file=directory/name;size=0
    try:
        with file.open('wb') as stream:
            while chunk:=await upload.read(1024*1024):
                size+=len(chunk)
                if size>max_mb*1024*1024:raise ServiceError('upload_size',f'The upload is larger than {max_mb:g} MB.',413)
                stream.write(chunk)
        value={'id':identity,'label':name,'purpose':purpose,'bytes':size};atomic_text(directory/'upload.json',json.dumps(value));return value
    except BaseException:
        import shutil
        shutil.rmtree(directory);raise
    finally:await upload.close()


def upload_path(folder: Path,identity: str,purpose: str | None = None) -> Path:
    directory=safe_path(folder,identity);meta=json.loads((directory/'upload.json').read_text(encoding='utf-8'))
    if purpose and meta['purpose']!=purpose:raise ServiceError('upload_type','Choose a '+purpose+' upload.')
    return safe_path(directory,meta['label'])


async def request_body(request: Any,service: Any,purpose: str | None = None) -> dict:
    """Translate JSON or multipart into the same engine upload-ID request."""
    if not request.headers.get('content-type','').startswith('multipart/'):return await request.json()
    form=await request.form();body={**dict(request.query_params),**{key:value for key,value in form.items() if not hasattr(value,'read')}};ids=[]
    for key,value in form.multi_items():
        if not hasattr(value,'read'):continue
        kind=purpose
        if kind is None:
            suffix=Path(value.filename or '').suffix.lower();kind=next((name for name in ('image','video','audio','font','script') if suffix in extensions(name)),None)
        if kind is None:raise ServiceError('upload_type','That file type is not supported.',415)
        ids.append((await service.upload(value,kind))['id'])
    if ids:body['upload_id']=ids[0];body['upload_ids']=ids
    for key in ('own','force','overwrite'):
        if key in body:body[key]=str(body[key]).lower() in {'1','true','yes'}
    return body
