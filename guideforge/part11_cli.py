"""Thin command adapters for Part 11 engine services."""
import json
from typing import Any
from guideforge.config import Config
from guideforge.paths import repo_root,ensure_data


def command(args: Any,config: Config,console: Any) -> int | None:
    root=repo_root();result: Any=None
    if args.command=='styles':
        from guideforge.style_profiles import profiles,show_profile
        from guideforge.styles import new_profile
        from guideforge.job_overrides import use_style
        if args.action=='list':result=profiles(root)
        elif args.action=='show':result=show_profile(args.name,root=root)
        elif args.action=='new':result=str(new_profile(args.name,args.copy_source,root=root))
        else:result=use_style(args.id,args.name,config=config,root=root)
    elif args.command=='jobs' and args.action=='diff':
        from guideforge.changes import job_diff
        result=job_diff(args.id,args.stage,args.v1,args.v2,config=config,root=root)
    elif args.command=='stylefrom' and args.inputs:
        from guideforge.stylefrom import style_from_inputs
        result=style_from_inputs(args.source,args.inputs,overwrite=args.overwrite,config=config,root=root)
    elif args.command=='media':
        from guideforge.owner_media import add_media,list_media,remove_media,assign_media,set_media_mode
        from guideforge.video_frames import media_frames
        kwargs={'config':config,'root':root}
        if args.action=='add':result=add_media(args.id,args.files,mode=args.mode,scene=args.scene,own=args.own,**kwargs)
        elif args.action=='list':result=list_media(args.id,**kwargs)
        elif args.action=='remove':result=remove_media(args.id,args.file,**kwargs)
        elif args.action=='assign':result=assign_media(args.id,args.file,args.scene,**kwargs)
        elif args.action=='mode':result=set_media_mode(args.id,args.file,args.mode,own=args.own,**kwargs)
        else:result=media_frames(args.id,args.video,count=args.count,every=args.every,pick=args.pick,scenes=args.scenes.split(',') if args.scenes else None,**kwargs)
    elif args.command=='music' and args.action!='add':
        from guideforge.music import music_list,analyze_tracks,set_music_mood
        result=music_list(root) if args.action=='list' else analyze_tracks(args.file,root=root) if args.action=='analyze' else set_music_mood(args.file,args.mood,root=root)
    elif args.command in {'sources','searches','mychannel'}:
        from guideforge.discovery import sources,edit_sources,set_source_style
        kind={'sources':'profiles','searches':'searches','mychannel':'my_channels'}[args.command]
        if args.action=='sync':
            from guideforge.topics import sync_my_channels
            result=sync_my_channels(config=config,root=root)
        elif args.action=='style':result=set_source_style(kind,args.index,args.name,root=root)
        elif args.action!='list':result=edit_sources(kind,args.action,args.value,style=getattr(args,'style','auto'),root=root)
        else:result=sources(root)[kind]
    elif args.command=='discover':
        from guideforge.discovery import discover_report
        result=discover_report(args.limit,config=config,root=root,dry_run=args.dry_run)
        if not args.show_dropped:result.pop('dropped',None)
    else:return None
    console.print(json.dumps(result,ensure_ascii=False,indent=2));return 0
