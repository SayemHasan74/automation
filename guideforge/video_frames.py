"""Sharpness/luma/time-bucket frame selection without inventing unseen views."""
import json
import math
import statistics
import tempfile
from pathlib import Path
from typing import Any
import cv2
from guideforge.config import Config,get_config
from guideforge.media import tool,probe,extract_frame
from guideforge.subprocess_utils import run_command
from guideforge.visual_utils import dhash,hamming,contact_sheet
from guideforge.paths import ensure_data,repo_root,sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.errors import GuideForgeError


def select_frames(candidates: list[dict],duration: float,count: int) -> list[dict]:
    if count<1 or duration<=0:raise GuideForgeError('Count and duration must be positive')
    median=statistics.median([row['score'] for row in candidates]) if candidates else 0
    valid=[row for row in candidates if 25<=row['luma']<=235 and row['score']>=.2*median]
    kept=[];used=set()
    for bucket in range(count):
        pool=[row for row in valid if min(count-1,int(row['timestamp']/duration*count))==bucket]
        pool=sorted(pool,key=lambda row:(-row['score'],row['timestamp']))
        extra=sorted(valid,key=lambda row:(-row['score'],row['timestamp']))
        for row in [*pool,*extra]:
            if row['timestamp'] in used or any(hamming(row['hash'],old['hash'])<=6 for old in kept):continue
            kept.append(row);used.add(row['timestamp']);break
    return sorted(kept,key=lambda row:row['timestamp'])


def extract_video_frames(video: Path,out_dir: Path, *, config: Config | None = None,count: int | None = None,every: float | None = None) -> dict:
    config=config or get_config();info=probe(video);duration=info['duration_s'];count=count or config.media.frame_default_count
    if every is not None:
        if every<=0:raise GuideForgeError('Frame interval must be positive')
        count=math.ceil(duration/every)
    if count>config.media.max_images_per_job:raise GuideForgeError('Frame count exceeds the job media limit')
    out_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='guideforge-frames-') as temporary:
        folder=Path(temporary);fps=config.media.frame_candidates_per_second
        run_command([tool('ffmpeg'),'-y','-i',str(video),'-vf',f'fps={fps},scale=640:-2','-q:v','3',str(folder/'candidate_%06d.jpg')],timeout=config.download.max_duration_sec+120)
        candidates=[]
        for index,path in enumerate(sorted(folder.glob('candidate_*.jpg'))):
            from PIL import Image
            import numpy as np
            with Image.open(path) as picture:pixels=np.asarray(picture.convert('L'))
            if pixels is not None:candidates.append({'timestamp':min(duration-.001,index/fps),'score':float(cv2.Laplacian(pixels,cv2.CV_64F).var()),'luma':float(pixels.mean()),'hash':dhash(path)})
        selected=select_frames(candidates,duration,count);output=[]
        for index,row in enumerate(selected,1):
            path=out_dir/f'frame_{index:02}.jpg';extract_frame(video,row['timestamp'],path);output.append({'file':path.name,'timestamp':row['timestamp'],'score':row['score']})
    if not output:raise GuideForgeError('No clear, sufficiently lit, distinct video frames were found')
    atomic_text(out_dir/'frames.json',json.dumps(output,indent=2));contact_sheet([out_dir/r['file'] for r in output],[f"{r['timestamp']:.2f}s" for r in output],out_dir/'frames_sheet.jpg')
    return {'frames':output,'sheet':str(out_dir/'frames_sheet.jpg'),'warnings':[] if len(output)==count else [f'Only {len(output)} distinct usable frames were available; requested {count}.']}


def media_frames(job_id: str,video: str | None = None, *, count: int | None = None,every: float | None = None,pick: str = 'auto',scenes: list[str] | None = None,config: Config | None = None,root: Path | None = None) -> dict:
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root)
    from guideforge.db.connection import connect
    from guideforge.db.repo import get_job
    from guideforge.providers.registry import get_provider
    from guideforge.urlnorm import normalize_source
    from guideforge.owner_media import add_media,list_media,media_folder,match_media
    with connect(data/'guideforge.db') as db:job=get_job(db,job_id);source=video or job['source_url']
    if not source:raise GuideForgeError('Supply a video or a job with a source')
    path=Path(source).expanduser()
    if not path.is_file():
        clean,key,kind=normalize_source(source);provider=get_provider('download',config.providers.download,config=config,root=root) if config.providers.download!='fake' else get_provider('download','fake')
        path=provider.fetch(clean,data/'downloads'/sanitize_name(key)).video_path
    result=extract_video_frames(path,media_folder(data/'jobs'/job_id)/'extracted',config=config,count=count,every=every)
    added=[]
    for index,row in enumerate(result['frames']):
        file=media_folder(data/'jobs'/job_id)/'extracted'/row['file'];before=set(r['file'] for r in list_media(job_id,config=config,root=root))
        rows=add_media(job_id,[file],mode='restyle',own=False,origin='frame',scene=scenes[index] if scenes and index<len(scenes) else None,config=config,root=root)
        matched=next((r for r in rows if r['file'] not in before),next(r for r in rows if r['file'].startswith(file.stem+'-')));added.append({**row,'file':matched['file']})
    folder=media_folder(data/'jobs'/job_id);atomic_text(folder/'frames.json',json.dumps(added,indent=2));contact_sheet([folder/r['file'] for r in added],[f"{r['timestamp']:.2f}s" for r in added],folder/'frames_sheet.jpg')
    if pick=='auto':
        from guideforge.job_runtime import open_job
        from guideforge.part4_artifacts import stage_json
        with open_job(job_id,config=config,root=root) as ctx:
            if 'scene_plan' in ctx.results:
                _,warnings=match_media(ctx,stage_json(ctx,'scene_plan','json')['scenes']);result['warnings'].extend(warnings)
    return {'frames':added,'sheet':str(folder/'frames_sheet.jpg'),'warnings':result['warnings']}
