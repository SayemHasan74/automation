"""Job-owned media manifests, ownership guards and repeatable scene assignment."""
import hashlib
import json
import logging
import shutil
from pathlib import Path
from typing import Any
from PIL import Image,ImageOps,ImageFilter,ImageEnhance
from guideforge.config import Config,get_config
from guideforge.paths import ensure_data,repo_root,sanitize_name
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import get_job,now
from guideforge.errors import GuideForgeError
from guideforge.platform_utils import atomic_text

IMAGE_EXTENSIONS=frozenset({'.png','.jpg','.jpeg','.webp'})
MODES=frozenset({'as_is','restyle','reference'})


def media_folder(job_dir: Path) -> Path:
    folder=job_dir/'inputs/owner_media';folder.mkdir(parents=True,exist_ok=True);return folder


def list_media(job_id: str, *, config: Config | None = None,root: Path | None = None) -> list[dict]:
    data=ensure_data(config or get_config(),root)
    with connect(data/'guideforge.db') as db:
        migrate(db);get_job(db,job_id)
        return [dict(row) for row in db.execute('SELECT * FROM job_media WHERE job_id=? ORDER BY added_at,file',(job_id,))]


def _manifest(db: Any,job_id: str,folder: Path) -> None:
    rows=[dict(row) for row in db.execute('SELECT * FROM job_media WHERE job_id=? ORDER BY added_at,file',(job_id,))]
    atomic_text(folder/'map.json',json.dumps({'files':rows},indent=2,ensure_ascii=False))


def validate_image(file: Path,config: Config) -> None:
    if file.suffix.lower() not in IMAGE_EXTENSIONS:raise GuideForgeError('Use a jpg, png or webp image')
    if file.stat().st_size>config.media.max_image_mb*1024*1024:raise GuideForgeError(f'Image exceeds {config.media.max_image_mb:g} MB')
    try:
        with Image.open(file) as image:image.verify()
    except Exception as exc:raise GuideForgeError('Image could not be opened') from exc


def add_media(job_id: str,files: list[Path], *, mode: str = 'as_is',scene: str | int | None = None,own: bool | None = None,origin: str = 'owner',config: Config | None = None,root: Path | None = None) -> list[dict]:
    config=config or get_config();data=ensure_data(config,root)
    if mode not in MODES:raise GuideForgeError('Mode must be as_is, restyle or reference')
    ownership=(origin=='owner') if own is None else own
    if mode=='as_is' and not ownership and config.media.as_is_requires_own_flag:raise GuideForgeError('Third-party frames need explicit --own before as_is use; otherwise choose restyle')
    for file in files:validate_image(Path(file),config)
    folder=media_folder(data/'jobs'/job_id)
    with connect(data/'guideforge.db') as db:
        migrate(db);get_job(db,job_id);count=db.execute('SELECT COUNT(*) FROM job_media WHERE job_id=?',(job_id,)).fetchone()[0]
        names={sanitize_name(Path(f).stem)+'-'+hashlib.sha256(Path(f).read_bytes()).hexdigest()[:8]+Path(f).suffix.lower() for f in files}
        existing={r[0] for r in db.execute('SELECT file FROM job_media WHERE job_id=?',(job_id,))}
        if count+len(names-existing)>config.media.max_images_per_job:raise GuideForgeError('Too many images for this job')
        with db:
            for source in files:
                source=Path(source);name=sanitize_name(source.stem)+'-'+hashlib.sha256(source.read_bytes()).hexdigest()[:8]+source.suffix.lower();target=folder/name
                if not target.exists():shutil.copyfile(source,target)
                db.execute('INSERT INTO job_media(job_id,file,mode,own,scene_id,origin,added_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(job_id,file) DO UPDATE SET mode=excluded.mode,own=excluded.own,scene_id=COALESCE(excluded.scene_id,job_media.scene_id)',(job_id,name,mode,int(ownership),str(scene) if scene is not None else None,origin,now()))
        _manifest(db,job_id,folder)
    if origin=='frame' and ownership and mode=='as_is':ownership_warning(data/'jobs'/job_id)
    return list_media(job_id,config=config,root=root)


def ownership_warning(job_dir: Path) -> None:
    with (job_dir/'job.log').open('a',encoding='utf-8') as stream:stream.write('WARNING: owner explicitly asserted --own for a source-video frame; permission is the owner’s responsibility.\n')


def set_media_mode(job_id: str,file: str,mode: str, *, own: bool = False,config: Config | None = None,root: Path | None = None) -> list[dict]:
    config=config or get_config();data=ensure_data(config,root)
    if mode not in MODES:raise GuideForgeError('Unknown media mode')
    with connect(data/'guideforge.db') as db:
        migrate(db);row=db.execute('SELECT * FROM job_media WHERE job_id=? AND file=?',(job_id,file)).fetchone()
        if row is None:raise GuideForgeError('No attached image with that name')
        if mode=='as_is' and not (row['own'] or own) and config.media.as_is_requires_own_flag:raise GuideForgeError('This frame is not owner-owned; use restyle or explicitly assert --own')
        with db:db.execute('UPDATE job_media SET mode=?,own=? WHERE job_id=? AND file=?',(mode,int(bool(row['own'] or own)),job_id,file))
        _manifest(db,job_id,media_folder(data/'jobs'/job_id))
        if own and not row['own']:ownership_warning(data/'jobs'/job_id)
    return list_media(job_id,config=config,root=root)


def assign_media(job_id: str,file: str,scene: str | int | None, *, config: Config | None = None,root: Path | None = None) -> list[dict]:
    data=ensure_data(config or get_config(),root)
    with connect(data/'guideforge.db') as db:
        migrate(db)
        with db:
            if not db.execute('UPDATE job_media SET scene_id=? WHERE job_id=? AND file=?',(str(scene) if scene is not None else None,job_id,file)).rowcount:raise GuideForgeError('Unknown media file')
        _manifest(db,job_id,media_folder(data/'jobs'/job_id))
    return list_media(job_id,config=config,root=root)


def remove_media(job_id: str,file: str, *, config: Config | None = None,root: Path | None = None) -> list[dict]:
    data=ensure_data(config or get_config(),root)
    with connect(data/'guideforge.db') as db:
        migrate(db)
        with db:
            if not db.execute('DELETE FROM job_media WHERE job_id=? AND file=?',(job_id,file)).rowcount:raise GuideForgeError('Unknown media file')
        folder=media_folder(data/'jobs'/job_id);(folder/sanitize_name(file)).unlink(missing_ok=True);_manifest(db,job_id,folder)
    return list_media(job_id,config=config,root=root)


def fallback_indices(n: int,m: int) -> list[int]:
    if m<=0:return []
    n=min(n,m)
    return [0] if n==1 else [round(k*(m-1)/(n-1)) for k in range(n)] if n else []


def match_media(ctx: Any,scenes: list[dict], *, use_llm: bool = True) -> tuple[dict[str,dict],list[str]]:
    rows=list_media(ctx.job_id,config=ctx.config,root=ctx.root) if (ctx.job_dir/'inputs/owner_media/map.json').exists() else [];ids=[s['id'] for s in scenes];assigned={};unassigned=[];warnings=[]
    for row in rows:
        scene=row['scene_id']
        if scene and scene.isdigit():scene=ids[int(scene)-1] if 1<=int(scene)<=len(ids) else None
        if scene in ids:
            if scene in assigned:warnings.append('Several images target '+scene+'; the last explicit assignment wins')
            assigned[scene]=row
        elif row['scene_id']:raise GuideForgeError('Assigned media scene is not in the current plan: '+row['scene_id'])
        else:unassigned.append(row)
    available=[identity for identity in ids if identity not in assigned]
    if len(unassigned)>len(available):warnings.append('More images than free scenes; keeping the first images by attachment order')
    pending=unassigned[:len(available)];mapped={}
    if pending and available and use_llm and ctx.config.llm.provider!='fake':
        try:
            from guideforge.visual_utils import contact_sheet
            sheet=ctx.job_dir/'inputs/media_sheet.jpg';contact_sheet([media_folder(ctx.job_dir)/r['file'] for r in pending],[r['file'] for r in pending],sheet)
            schema={'type':'object','properties':{'assignments':{'type':'array','items':{'type':'object','properties':{'scene_id':{'type':'string'},'file':{'type':'string'}},'required':['scene_id','file'],'additionalProperties':False}}},'required':['assignments'],'additionalProperties':False}
            prompt='TASK: media_match\nAssign each attached picture to one free scene. Use existing file and scene IDs once.\n'+json.dumps({'files':[r['file'] for r in pending],'scenes':[{'scene_id':s['id'],'summary':' '.join(s.get('beat_texts',[])) or s['visual']['image_prompt']} for s in scenes if s['id'] in available]})
            result=ctx.complete('media_match',prompt,schema=schema,images=[sheet]).json['assignments']
            for value in result:
                if value['scene_id'] not in available or value['file'] not in {r['file'] for r in pending} or value['scene_id'] in mapped or value['file'] in {r['file'] for r in mapped.values()}:raise ValueError('Invalid media assignment')
                mapped[value['scene_id']]=next(r for r in pending if r['file']==value['file'])
            if len(mapped)!=len(pending):raise ValueError('Incomplete media assignment')
        except Exception:warnings.append('Media matching unavailable; using even distribution');mapped={}
    if not mapped:
        mapped={available[index]:row for index,row in zip(fallback_indices(len(pending),len(available)),pending)}
    assigned.update(mapped)
    for scene,row in assigned.items():
        if row['scene_id']!=scene:assign_media(ctx.job_id,row['file'],scene,config=ctx.config,root=ctx.root)
    return assigned,warnings


def media_fingerprint(job_dir: Path) -> list[dict]:
    path=media_folder(job_dir)/'map.json'
    if not path.exists():return []
    return [{'hash':hashlib.sha256((path.parent/row['file']).read_bytes()).hexdigest(),'mode':row['mode'],'own':row['own'],'scene_id':row['scene_id']} for row in json.loads(path.read_text(encoding='utf-8'))['files']]


def fit_owner_image(source: Path,out: Path,width: int,height: int, *, crop_limit: float = .35,centroid: tuple[float,float] | None = None,depth_map: Path | None = None) -> dict:
    if depth_map and depth_map.is_file():
        import numpy as np
        with Image.open(depth_map) as depth:
            weights=np.asarray(depth.convert('L'),dtype=float);total=weights.sum()
            if total:
                y,x=np.indices(weights.shape);centroid=(float((x*weights).sum()/total/max(1,weights.shape[1]-1)),float((y*weights).sum()/total/max(1,weights.shape[0]-1)))
    with Image.open(source) as opened:
        image=ImageOps.exif_transpose(opened).convert('RGB');scale=max(width/image.width,height/image.height);visible=(width*height)/(image.width*image.height*scale*scale);cropped=1-visible
        if cropped>crop_limit:
            result=ImageEnhance.Brightness(ImageOps.fit(image,(width,height)).filter(ImageFilter.GaussianBlur(40))).enhance(.75);foreground=ImageOps.contain(image,(width,height),Image.Resampling.LANCZOS);result.paste(foreground,((width-foreground.width)//2,(height-foreground.height)//2));mode='blurred_fill'
        else:result=ImageOps.fit(image,(width,height),Image.Resampling.LANCZOS,centering=centroid or (.5,.5));mode='cover'
        out.parent.mkdir(parents=True,exist_ok=True);result.save(out,format='PNG');return {'fit':mode,'cropped_share':cropped}
