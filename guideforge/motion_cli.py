"""Preview and demo commands reuse the same manifest and renderer as stage 09."""
import json
import logging
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4
from guideforge.config import Config
from guideforge.core.context import JobContext
from guideforge.core.hashing import load_style
from guideforge.core.pipeline import current_result,run_job
from guideforge.core.registry import get_stages
from guideforge.db.connection import connect
from guideforge.db.repo import get_job
from guideforge.errors import GuideForgeError
from guideforge.paths import repo_root,ensure_data,sanitize_name
from guideforge.render import render_video,render_still
from guideforge.render_manifest import build_manifest
from guideforge.motion_demo import build_demo


def preview_context(job_id: str,config: Config,root: Path,folder: Path) -> JobContext:
    data=ensure_data(config,root);db=connect(data/'guideforge.db')
    try:
        job=get_job(db,job_id);cfg=Config.model_validate(json.loads(job['config_snapshot_json']))
        cfg.render=config.render.model_copy(deep=True)
        style,_=load_style(root/'style',job['style_name']);job_dir=data/'jobs'/job_id
        ctx=JobContext(job_id,job_dir,cfg,style,{},db,logging.getLogger('guideforge.preview'));ctx.root=root;ctx.directories['render']=folder
        for stage in get_stages():
            if stage.name not in {'scene_plan','voice','visuals'}:continue
            current=current_result(db,job_id,stage,job_dir)
            if current is None:raise GuideForgeError(f'Preview needs a finished {stage.name} stage')
            _,result,path=current;ctx.results[stage.name]=result;ctx.directories[stage.name]=path
        return ctx
    except Exception:
        db.close();raise


def motion_command(args: Any,config: Config,console: Any) -> int:
    root=repo_root();data=ensure_data(config)
    scale=args.scale if args.scale is not None else config.render.preview_scale
    if scale<=0:raise GuideForgeError('Render scale must be positive')
    if args.command=='render':
        status=run_job(args.id,from_stage='render',up_to='render',config=config,render_scale=args.scale,force_stages={'render'})
        console.print(f'{args.id}: {status}');return 0
    if args.command=='preview' and not args.id:
        console.print('Preview needs a job id; run: python run.py preview JOB_ID');return 2
    folder=data/'cache/render_preview'/uuid4().hex;folder.mkdir(parents=True)
    ctx=None
    try:
        if args.command=='motion':
            manifest=build_demo(folder,config,root,args.scene_seconds)
            if getattr(args,'captions',None):
                manifest['style']['captions']['style']=args.captions
                from guideforge.platform_utils import atomic_text
                atomic_text(folder/'render_manifest.json',json.dumps(manifest,indent=2))
            out=args.out or data/'previews/motion_demo.mp4'
            result=render_video(folder/'render_manifest.json',folder/'public',out,scale,config=config,root=root,report=console.print)
            console.print(f'{out} | {manifest["duration_frames"]/manifest["fps"]:.3f} seconds | GL {result.gl} | render {result.seconds:.3f} seconds')
        else:
            ctx=preview_context(args.id,config,root,folder);manifest=build_manifest(ctx)
            if args.scene or args.frame is not None:
                selected=next((scene for scene in manifest['scenes'] if scene['id']==args.scene),None) if args.scene else None
                if args.scene and selected is None:raise GuideForgeError(f'Unknown scene: {args.scene}')
                frame=args.frame if args.frame is not None else (selected['start_f']+selected['end_f'])//2
                if not 0<=frame<manifest['duration_frames']:raise GuideForgeError('Preview frame is outside the video')
                out=args.out or data/'previews'/f'{sanitize_name(args.id)}_frame_{frame}.png'
                result=render_still(folder/'render_manifest.json',folder/'public',out,frame,scale,config=ctx.config,root=root,report=console.print)
            else:
                if args.seconds<=0:raise GuideForgeError('Preview seconds must be positive')
                end=min(manifest['duration_frames']-1,max(0,round(args.seconds*manifest['fps'])-1));out=args.out or data/'previews'/f'{sanitize_name(args.id)}_preview.mp4'
                result=render_video(folder/'render_manifest.json',folder/'public',out,scale,frames=(0,end),config=ctx.config,root=root,report=console.print)
            console.print(f'{out} | GL {result.gl} | render {result.seconds:.3f} seconds')
        for warning in result.warnings:console.print('Warning: '+warning)
        return 0
    finally:
        if ctx:ctx.db.close()
        shutil.rmtree(folder)
