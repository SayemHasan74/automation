"""Stage 08: cacheable final-size scenes, near-white depth, layers and audio picks."""
import hashlib
import json
import secrets
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4
from PIL import Image
from guideforge.assets import background_path,VIDEO_EXTENSIONS,music_choice,sfx_choice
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
    source=scene["visual"]["source"];active=visual.get("background",{}).get("active","")
    if active and (scene["layout"]=="text_only" or source=="abstract_background"):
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
        version="1"
        reads=["scene_plan","understand","voice"]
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
            format_name=ctx.config.video.formats[0]
            dims=getattr(ctx.config.video,format_name);size=(dims.width,dims.height)
            raw_size=gen_size(format_name,cfg)
            cache=data/"cache/images";cache.mkdir(parents=True,exist_ok=True)
            depth_cache=data/"cache/depth";depth_cache.mkdir(parents=True,exist_ok=True)
            warnings=[];scenes=[];files={};names=set()
            codex=ctx.config.providers.image=="codex_imagegen"
            for scene in plan["scenes"]:
                identifier=scene["id"]
                safe=sanitize_name(identifier)
                if safe in names:
                    raise ImageError(f"Scene path collision: {identifier}")
                names.add(safe);scene_dir=folder/"scenes"/safe;scene_dir.mkdir(parents=True,exist_ok=True)
                kind,reference,notices=select_mode(scene,style,cfg,ctx.stage_dir("understand"),root)
                prompt,negative=build_prompt(scene,style,cfg.source_prompt_prefix,cfg.negative_extra)
                seed=None;strength=None;distance=None;attempts=0;fallback=False;cached=False;background_video=None
                def generate(attempt: int,ref: Path | None) -> tuple[Path,bool,int,float | None]:
                    rerolls_path=ctx.job_dir/'rerolls.json'
                    rerolls=json.loads(rerolls_path.read_text(encoding='utf-8')) if rerolls_path.is_file() else {}
                    attempt+=int(rerolls.get(identifier,0))
                    number=seed_for(ctx.job_id,identifier,attempt) if cfg.seed_mode=="job_scene" else secrets.randbits(32)
                    amount=strength_for(scene["visual"]["reference_strength"],attempt,cfg) if ref and not codex else None
                    variant=f"{scene['visual']['reference_strength']}:{attempt}" if ref and codex else (f"reroll:{attempt}" if attempt else "")
                    key=image_cache_key(ctx.config.providers.image,cfg.model,prompt,negative,number,raw_size,amount,cfg.steps,ref,variant+hashlib.sha256((root/"prompts/image_gen.md").read_bytes()).hexdigest() if codex else variant)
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
                            ctx.providers["image"].generate(prompt+(f". Create fresh composition variant {attempt} with different framing and lighting." if codex and not ref and attempt else ""),temporary,width=raw_size[0],height=raw_size[1],seed=number,reference=ref,negative=negative,strength=amount,steps=cfg.steps,variant=variant)
                            if is_flat(temporary):
                                raise ImageError(f"Flat image for scene {identifier}")
                            atomic_bytes(path,temporary.read_bytes())
                        finally:
                            temporary.unlink(missing_ok=True)
                    return path,hit,number,amount
                if kind=="background":
                    raw=reference
                    if reference.suffix.lower() in VIDEO_EXTENSIONS:
                        from guideforge.media import tool
                        from guideforge.subprocess_utils import run_command
                        raw=scene_dir/"background_frame.png"
                        run_command([tool("ffmpeg"),"-y","-ss","0","-i",str(reference),"-frames:v","1",str(raw)],timeout=60)
                        background_video=reference.relative_to(root/"assets/backgrounds").as_posix()
                else:
                    accepted=False
                    if kind=="restyle":
                        for attempt in range(cfg.max_restyle_attempts):
                            raw,cached,seed,strength=generate(attempt,reference);attempts+=1
                            distance=hamming(dhash(raw),dhash(reference))
                            if distance>=cfg.min_dhash_distance:
                                accepted=True;break
                        if not accepted:
                            fallback=True;kind="generated"
                            notices.append("Restyle stayed too similar; used text-only generation")
                    if kind=="generated":
                        raw,cached,seed,strength=generate(cfg.max_restyle_attempts if fallback else 0,None)
                        attempts+=1
                with Image.open(raw) as opened:
                    image=cover_crop(opened.convert("RGB"),*size)
                    if kind!="background" and is_flat(image):
                        raise ImageError(f"Flat final image for scene {identifier}")
                    image.save(scene_dir/"image.png")
                meta={"scene_id":identifier,"kind":kind,"image":(scene_dir/"image.png").relative_to(folder).as_posix(),"depth":None,"fg":None,"bg":None,"prompt":prompt,"negative":negative,"seed":seed,"model":None if kind=="background" else "codex-default" if codex else cfg.model,"strength":strength,"attempts":attempts,"dhash_distance":distance,"fallback_text_only":fallback,"cached":cached,"background_video":background_video,"warnings":notices}
                hint=scene["visual"]["depth_hint"]
                if kind!="background" and hint not in {"flat","ui_panel"} and cfg.depth:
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
                ctx.report_progress(f"Visual {identifier}: {kind}; cached={cached}")
            mood=plan["music_mood"]
            music=music_choice(mood,ctx.job_id,ctx.config.music.volume_db,root) if ctx.config.music.enabled else None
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
            rows=["# Visuals","",f"Narration length for music: {voice['duration_ms']/1000:.3f} seconds","","| Scene | Kind | Prompt | Strength | Distance | Depth/layers | Warnings |","| --- | --- | --- | --- | --- | --- | --- |"]
            for scene in scenes:
                values=[scene["scene_id"],scene["kind"],scene["prompt"][:60],str(scene["strength"]),str(scene["dhash_distance"]),f"{'yes' if scene['depth'] else 'no'}/{'yes' if scene['fg'] else 'no'}","; ".join(scene["warnings"])]
                rows.append("| "+" | ".join(v.replace("|","/").replace("\n"," ") for v in values)+" |")
            rows.extend(["",*("- Warning: "+warning for warning in warnings)])
            atomic_text(folder/"visuals.md","\n".join(rows)+"\n")
            contact_sheet([folder/s["image"] for s in scenes],[s["scene_id"] for s in scenes],folder/"sheet.jpg")
            files.update(json="visuals.json",summary="visuals.md",sheet="sheet.jpg",cover=scenes[0]["image"])
            return StageResult(data={"scene_count":len(scenes),"restyle_count":sum(s["kind"]=="restyle" for s in scenes),"fallback_count":sum(s["fallback_text_only"] for s in scenes),"cached_count":sum(s["cached"] for s in scenes),"warnings":warnings},files=files,warnings=warnings)
