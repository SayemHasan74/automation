"""Stage 08: cacheable final-size scenes, near-white depth, layers and audio picks."""
import hashlib
import json
import secrets
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4
from PIL import Image
from guideforge.assets import background_path,VIDEO_EXTENSIONS,sfx_choice
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage,StageResult
from guideforge.errors import ImageError
from guideforge.layers import extract_layers
from guideforge.part4_artifacts import stage_json
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text,atomic_bytes
from guideforge.visual_utils import build_prompt,cover_crop,gen_size,strength_for,seed_for,dhash,hamming,is_flat,image_cache_key,contact_sheet


def select_mode(scene: dict,visual: dict,cfg: Any,understand_dir: Path,root: Path) -> tuple[str,Path | None,list[str]]:
    from guideforge.car_guide import policy
    guide=policy({'visual.json':visual})
    if guide:
        identity=scene['visual'].get('key_frame_id','')
        reference=understand_dir/'frames'/f'key_{sanitize_name(identity)}.jpg' if identity else None
        if not reference or not reference.is_file():raise ImageError('Car-guide scene '+scene['id']+' has no source frame. Random generation is disabled.')
        return 'restyle',reference,[]
    source=scene["visual"]["source"];background=visual.get("background",{});active=background.get("file") or background.get("active","")
    if active and (background.get("mode")=="always" or scene["layout"]=="text_only" or source=="abstract_background"):
        try:
            return "background",background_path(active,root),[]
        except Exception:
            pass
    if source=="key_frame_restyle":
        identifier=scene["visual"].get("key_frame_id","")
        reference=understand_dir/"frames"/f"key_{sanitize_name(identifier)}.jpg" if identifier else None
        if cfg.allow_key_frame_restyle and reference and reference.is_file():
            return "restyle",reference,[]
        return "generated",None,["Key frame missing or restyle disabled; using text generation"]
    return "generated",None,[]


def register(registry: StageRegistry) -> None:
    @registry.register
    class VisualsStage(Stage):
        name="visuals"
        order=8
        version="8"
        reads=["scene_plan","understand","voice","ingest"]
        uses_style=True
        uses_llm=False
        uses_gpu=True
        config_keys=("providers.image","providers.depth","images","video","music","sfx")

        def run(self,ctx: JobContext) -> StageResult:
            cfg=ctx.config.images;root=ctx.root
            folder=ctx.stage_dir(self.name);data=ctx.job_dir.parent.parent
            plan=stage_json(ctx,"scene_plan","json")
            voice=ctx.previous("voice").data
            style=ctx.style["visual.json"]
            from guideforge.car_guide import policy,map_frames,review_image,record_review
            from guideforge.part4_artifacts import extracted_frames
            guide=policy(ctx.style)
            maps=[]
            if guide:
                understanding=stage_json(ctx,'understand','json')
                frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'))
                maps=map_frames(frames,ctx.stage_dir('understand'),guide)
            frame_lookup={f['id']:f for f in frames} if guide else {}
            map_ids={f['id'] for f in frames if f.get('kind')=='map'} if guide else set()
            map_scenes=[s for s in plan['scenes'] if s['visual'].get('key_frame_id') in map_ids]
            map_sequence_scene=max(map_scenes,key=lambda s:s.get('est_seconds',0))['id'] if map_scenes else None
            format_name=ctx.config.video.formats[0]
            dims=getattr(ctx.config.video,format_name);size=(dims.width,dims.height)
            raw_size=gen_size(format_name,cfg)
            cache=data/"cache/images";cache.mkdir(parents=True,exist_ok=True)
            depth_cache=data/"cache/depth";depth_cache.mkdir(parents=True,exist_ok=True)
            from guideforge.owner_media import match_media,media_folder,fit_owner_image
            assigned,media_warnings=match_media(ctx,plan['scenes'])
            from guideforge.styles import effective_files
            style_references=[path for name,path in sorted(effective_files(root/'style',ctx.config.style.active).items()) if name.startswith('refs/')][:2]
            warnings=list(media_warnings);scenes=[];files={};names=set()
            codex=ctx.config.providers.image=="codex_imagegen"
            for image_index,scene in enumerate(plan["scenes"],1):
                ctx.progress(i=image_index,n=len(plan["scenes"]))
                identifier=scene["id"]
                safe=sanitize_name(identifier)
                if safe in names:
                    raise ImageError(f"Scene path collision: {identifier}")
                names.add(safe);scene_dir=folder/"scenes"/safe;scene_dir.mkdir(parents=True,exist_ok=True)
                kind,reference,notices=select_mode(scene,style,cfg,ctx.stage_dir("understand"),root)
                reference_info=frame_lookup.get(scene['visual'].get('key_frame_id'),{})
                hero_shot=bool(guide.get('prefer_full_car_hero') and (image_index==1 or reference_info.get('shot_role')=='vehicle_hero'))
                owner=assigned.get(identifier);fit_info={}
                if owner:
                    reference=media_folder(ctx.job_dir)/owner['file'];kind=owner['mode']
                    if kind=='as_is' and not guide:
                        fit_info=fit_owner_image(reference,scene_dir/'owner_fitted.png',*size,crop_limit=ctx.config.media.blur_fill_crop_limit)
                prompt,negative=build_prompt(scene,style,{} if guide else cfg.source_prompt_prefix,"" if guide else cfg.negative_extra)
                if guide.get('redraw_instructions'):prompt=guide['redraw_instructions']+' '+style['image_style']['look']
                if hero_shot:prompt+=' '+guide['hero_instructions']
                elif guide:prompt+=' Show only the actual action/location in the chosen source reference. Do not invent a container opening, trailer or route step that is absent.'
                from guideforge.job_instructions import with_job_instruction
                prompt=with_job_instruction(prompt,ctx.job_dir,ctx.style)
                feedback=ctx.job_dir/'redo/visuals.txt'
                if feedback.is_file():prompt+=' OWNER FEEDBACK (you must apply this): '+feedback.read_text(encoding='utf-8')
                repair=ctx.job_dir/'repairs/visuals.json'
                if repair.is_file():prompt+=' AUTOMATIC REPAIR: '+repair.read_text(encoding='utf-8')
                source_map=bool(guide and scene['visual'].get('key_frame_id') in map_ids)
                source_map_files=[];source_map_clip=None
                if source_map:
                    selected=[frame_lookup[ref] for ref in scene['visual'].get('map_reference_ids',[]) if ref in map_ids]
                    if not selected:selected=[frame_lookup[scene['visual']['key_frame_id']]]
                    selected=sorted(selected,key=lambda frame:frame.get('zoom_rank',0))
                    from guideforge.car_guide import map_views_for_duration
                    selected=map_views_for_duration(selected,scene['est_seconds'],guide)
                    for index,row in enumerate(selected):
                        target=scene_dir/f'map_{index+1:02}.png'
                        with Image.open(ctx.stage_dir('understand')/row['file']) as opened:opened.save(target,format='PNG')
                        source_map_files.append(target.relative_to(folder).as_posix())
                    if guide.get('map_mode')=='auto' and len(map_scenes)==1 and len(maps)==1 and identifier==map_sequence_scene:
                        from guideforge.car_guide import make_map_clip
                        from guideforge.errors import ToolError
                        try:clip,clip_warnings=make_map_clip(ctx,identifier,scene_dir,guide)
                        except (ToolError,ImageError) as exc:
                            clip=None;clip_warnings=['Map clip unavailable; using the selected real map screenshot(s): '+str(exc)]
                        notices.extend(clip_warnings)
                        if clip:source_map_clip=(scene_dir/clip).relative_to(folder).as_posix()
                if guide and reference:
                    with Image.open(reference) as opened:
                        ratio=(dims.width*(1-2*guide['frame_margin_pct']/100))/(dims.height*guide['frame_height_pct']/100) if guide.get('redraw_instructions') else opened.width/opened.height
                        longest=max(raw_size);raw_size=(round(longest*min(1,ratio)),round(longest*min(1,1/ratio)))
                seed=None;strength=None;distance=None;attempts=0;fallback=False;cached=False;background_video=None
                def generate(attempt: int,ref: Path | None) -> tuple[Path,bool,int,float | None]:
                    rerolls_path=ctx.job_dir/'rerolls.json'
                    rerolls=json.loads(rerolls_path.read_text(encoding='utf-8')) if rerolls_path.is_file() else {}
                    attempt+=int(rerolls.get(identifier,0))
                    number=seed_for(ctx.job_id,scene['visual'].get('key_frame_id') if guide.get('reuse_matching_frames') else identifier,attempt) if cfg.seed_mode=="job_scene" else secrets.randbits(32)
                    amount=strength_for(scene["visual"]["reference_strength"],attempt,cfg) if ref and not codex else None
                    variant=f"{'redraw' if guide.get('redraw_instructions') else 'preserve'}:{attempt}" if guide and ref else f"{scene['visual']['reference_strength']}:{attempt}" if ref and codex else (f"reroll:{attempt}" if attempt else "")
                    key=image_cache_key(ctx.config.providers.image,cfg.model,prompt,negative,number,raw_size,amount,cfg.steps,ref,variant+hashlib.sha256((root/"prompts/image_gen.md").read_bytes()).hexdigest() if codex else variant,style_references=style_references)
                    path=cache/f"{key}.png"
                    hit=False
                    if path.is_file():
                        try:
                            with Image.open(path) as opened:
                                opened.load();hit=not is_flat(opened)
                        except (OSError,ValueError):
                            pass
                    if not hit:
                        temporary=cache/f"{key}.{uuid4().hex}.tmp.png"
                        try:
                            ctx.providers["image"].generate(prompt+(f". Create fresh composition variant {attempt} with different framing and lighting." if codex and not ref and attempt else ""),temporary,width=raw_size[0],height=raw_size[1],seed=number,reference=ref,negative=negative,strength=amount,steps=cfg.steps,variant=variant,**({"style_references":style_references} if codex else {}))
                            if is_flat(temporary):
                                raise ImageError(f"Flat image for scene {identifier}")
                            atomic_bytes(path,temporary.read_bytes())
                        finally:
                            temporary.unlink(missing_ok=True)
                    return path,hit,number,amount
                if source_map:
                    raw=folder/source_map_files[0];kind='source_map'
                    notices.append('Actual source map views retained without regeneration; no ownership assertion was added.')
                elif kind=='as_is':
                    raw=reference if guide else scene_dir/'owner_fitted.png'
                elif kind=="background":
                    raw=reference
                    if reference.suffix.lower() in VIDEO_EXTENSIONS:
                        from guideforge.media import tool
                        from guideforge.subprocess_utils import run_command
                        raw=scene_dir/"background_frame.png"
                        run_command([tool("ffmpeg"),"-y","-ss","0","-i",str(reference),"-frames:v","1",str(raw)],timeout=60)
                        background_video=reference.relative_to(root/"assets/backgrounds").as_posix()
                else:
                    accepted=False
                    if guide and kind in {'restyle','reference'}:
                        if not reference:raise ImageError('A car-guide image requires its source reference.')
                        for attempt in range(guide['review_attempts']):
                            raw,cached,seed,strength=generate(attempt,reference);attempts+=1
                            verdict=review_image(ctx,reference,raw,{**guide,'hero_shot':hero_shot});record_review(scene_dir,reference,verdict)
                            outfit_ok=not guide.get('require_outfit_change') or verdict.get('outfit_changed',False)
                            hair_ok=not guide.get('require_hairstyle_change') or verdict.get('hairstyle_changed',False)
                            if verdict['faithful'] and verdict.get('visibly_redrawn',False) and outfit_ok and hair_ok and (not hero_shot or verdict.get('hero_shot_ok',False)):accepted=True;break
                            if hero_shot and not verdict.get('hero_shot_ok',False):verdict['issues'].append('Hero must show the complete car attractively, not only its rear or exhaust.')
                            if not verdict.get('visibly_redrawn',False):verdict['issues'].append('The result is too similar to the source; visibly redraw the materials, lighting and clothing without changing the guide location.')
                            if not outfit_ok:verdict['issues'].append('Change the visible character to a different everyday outfit while preserving the action and location.')
                            if not hair_ok:verdict['issues'].append('Give the visible character a clearly different natural hairstyle: change the cut, length or arrangement, not just lighting. Preserve the action and location.')
                            prompt+=' CORRECT THESE ISSUES IN THE NEXT REGENERATION: '+'; '.join(verdict['issues'])
                        if not accepted:raise ImageError('Scene '+identifier+' changed source details: '+'; '.join(verdict['issues'])+'. No unrelated fallback image was accepted.')
                    elif kind=="restyle":
                        for attempt in range(cfg.max_restyle_attempts):
                            raw,cached,seed,strength=generate(attempt,reference);attempts+=1
                            distance=hamming(dhash(raw),dhash(reference))
                            if distance>=cfg.min_dhash_distance:
                                accepted=True;break
                        if not accepted:
                            fallback=True;kind="generated"
                            notices.append("Restyle stayed too similar; used text-only generation")
                    if kind in {"generated","reference"} and not (guide and accepted):
                        raw,cached,seed,strength=generate(cfg.max_restyle_attempts if fallback else 0,reference if kind=="reference" else None)
                        attempts+=1
                with Image.open(raw) as opened:
                    image=opened.convert("RGB") if guide else cover_crop(opened.convert("RGB"),*size)
                    if kind not in {"background","as_is"} and is_flat(image):
                        raise ImageError(f"Flat final image for scene {identifier}")
                    image.save(scene_dir/"image.png")
                meta={"scene_id":identifier,"kind":kind,"image":(scene_dir/"image.png").relative_to(folder).as_posix(),"depth":None,"fg":None,"bg":None,"prompt":prompt,"negative":negative,"seed":seed,"model":None if kind in {"background","source_map"} else "codex-default" if codex else cfg.model,"strength":strength,"attempts":attempts,"dhash_distance":distance,"fallback_text_only":fallback,"cached":cached,"background_video":background_video,"warnings":notices}
                if guide:meta.update(source_map_files=source_map_files,source_map_clip=source_map_clip,image_fit='contain' if hero_shot else None,hero_shot=hero_shot,source_reference=scene['visual'].get('key_frame_id'),preserve_aspect=True)
                if guide and (scene_dir/'fidelity.json').exists():files[f'{identifier}_fidelity']=(scene_dir/'fidelity.json').relative_to(folder).as_posix()
                for index,path in enumerate(source_map_files):files[f'{identifier}_map_{index+1}']=path
                if source_map_clip:files[f'{identifier}_map_zoom']=source_map_clip
                meta.update(owner_media=owner['file'] if owner else None,owner_mode=owner['mode'] if owner else None,**fit_info)
                if codex:
                    meta['reference_fallback']=getattr(ctx.providers['image'],'last_metadata',{})
                    if len(meta['reference_fallback'].get('attempts',[]))>1:notices.append('Technical reference fallback: '+meta['reference_fallback']['fallback'])
                hint=scene["visual"]["depth_hint"]
                if not guide and kind!="background" and hint not in {"flat","ui_panel"} and cfg.depth:
                    if ctx.config.providers.image=="diffusers_local":
                        from guideforge.providers.image.diffusers_local import release_model
                        release_model()
                    depthkey=hashlib.sha256((hashlib.sha256((scene_dir/"image.png").read_bytes()).hexdigest()+cfg.depth_model+ctx.config.providers.depth).encode("utf-8")).hexdigest()
                    stored=depth_cache/f"{depthkey}.png"
                    if not stored.is_file():
                        depth=ctx.providers["depth"]
                        depth.estimate(scene_dir/"image.png",scene_dir/"depth.png")
                        notices.extend(getattr(depth,"warnings",[]))
                        # Fallback gradients are useful output but never poison the model cache.
                        if not getattr(depth,"warnings",[]):
                            atomic_bytes(stored,(scene_dir/"depth.png").read_bytes())
                    else:
                        shutil.copyfile(stored,scene_dir/"depth.png")
                    meta["depth"]=(scene_dir/"depth.png").relative_to(folder).as_posix()
                    if hint=="foreground_subject" and cfg.layers:
                        layers=extract_layers(scene_dir/"image.png",scene_dir/"depth.png",scene_dir,cfg.fg_min_area,cfg.fg_max_area)
                        meta["fg_area"]=layers.get("fg_area")
                        for key in ("fg","bg"):
                            if layers[key]:
                                meta[key]=layers[key].relative_to(folder).as_posix()
                        if layers.get("reason"):
                            notices.append(layers["reason"])
                warnings.extend(f"{identifier}: {notice}" for notice in notices)
                for key in ("image","depth","fg","bg"):
                    if meta[key]:
                        files[f"{identifier}_{key}"]=meta[key]
                atomic_text(scene_dir/"meta.json",json.dumps(meta,indent=2,ensure_ascii=False))
                files[f"{identifier}_meta"]=(scene_dir/"meta.json").relative_to(folder).as_posix()
                scenes.append(meta)
                if cached:
                    from guideforge.activity import emit
                    emit(ctx.job_id,"image_reused",data={"i":image_index,"n":len(plan["scenes"])})
                ctx.report_progress(f"Visual {identifier}: {kind}; cached={cached}")
            mood=plan["music_mood"]
            from guideforge.music import select_music
            overrides=ctx.job_dir/'job_overrides.json';job_options=json.loads(overrides.read_text(encoding='utf-8')) if overrides.exists() else {}
            audio_file=ctx.job_dir/'audio_override.json';audio_options=json.loads(audio_file.read_text(encoding='utf-8')) if audio_file.exists() else {}
            music,music_warnings=select_music(ctx.job_id,mood,sum(s.get('camera',{}).get('intensity',.5) for s in plan['scenes'])/max(1,len(plan['scenes'])),ctx.config,root,ctx.db,override=job_options.get('music'),reroll=audio_options.get('music_reroll',0))
            warnings.extend(music_warnings)
            if ctx.config.music.enabled and mood!="none" and not music:
                warnings.append(f"No music file for mood {mood}")
            effects=[]
            if ctx.config.sfx.enabled:
                for scene in plan["scenes"]:
                    if scene["sfx"]!="none":
                        effect=sfx_choice(scene["sfx"],scene["id"],ctx.config.sfx.volume_db,root)
                        if effect:
                            effects.append(effect)
                        else:
                            warnings.append(f"{scene['id']}: missing SFX {scene['sfx']}")
            output={"scenes":scenes,"music":music,"sfx":effects,"format":format_name,"size":list(size)}
            atomic_text(folder/"visuals.json",json.dumps(output,indent=2,ensure_ascii=False))
            if guide:
                from guideforge.db.repo import get_job
                job=get_job(ctx.db,ctx.job_id)
                source=job['source_url']
                media={'source':source,'reuse_rights':guide.get('reuse_rights','Not confirmed'),'items':[{'scene':row['scene_id'],'generated':row['kind'] not in {'source_map','as_is','background'},'reference':row.get('source_reference'),'source_map_views':row.get('source_map_files',[]),'source_map_zoom':row.get('source_map_clip')} for row in scenes]}
                atomic_text(folder/'media_sources.json',json.dumps(media,indent=2,ensure_ascii=False)+'\n')
                lines=['# Media sources and reuse','',f'Source reference: {source}',f'Reuse rights: {media["reuse_rights"]}','Generated imagery is not a guarantee of copyright clearance or monetization.','']
                lines += [f'- {row["scene"]}: '+('AI-generated source-based illustration' if row['generated'] else 'source map material or explicitly supplied asset') for row in media['items']]
                atomic_text(folder/'media_sources.md','\n'.join(lines)+'\n')
                files.update(media_sources='media_sources.json',media_disclosure='media_sources.md')
            rows=["# Visuals","",f"Narration length for music: {voice['duration_ms']/1000:.3f} seconds","","| Scene | Kind | Prompt | Strength | Distance | Depth/layers | Warnings |","| --- | --- | --- | --- | --- | --- | --- |"]
            for scene in scenes:
                values=[scene["scene_id"],scene["kind"],scene["prompt"][:60],str(scene["strength"]),str(scene["dhash_distance"]),f"{'yes' if scene['depth'] else 'no'}/{'yes' if scene['fg'] else 'no'}","; ".join(scene["warnings"])]
                rows.append("| "+" | ".join(v.replace("|","/").replace("\n"," ") for v in values)+" |")
            rows.extend(["",*("- Warning: "+warning for warning in warnings)])
            atomic_text(folder/"visuals.md","\n".join(rows)+"\n")
            contact_sheet([folder/s["image"] for s in scenes],[s["scene_id"] for s in scenes],folder/"sheet.jpg")
            files.update(json="visuals.json",summary="visuals.md",sheet="sheet.jpg",cover=scenes[0]["image"])
            return StageResult(data={"scene_count":len(scenes),"restyle_count":sum(s["kind"]=="restyle" for s in scenes),"fallback_count":sum(s["fallback_text_only"] for s in scenes),"cached_count":sum(s["cached"] for s in scenes),"warnings":warnings},files=files,warnings=warnings)
