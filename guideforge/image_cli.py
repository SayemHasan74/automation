"""Image smoke tests use exactly the same provider path as stage 08."""
import json
import time
from pathlib import Path
from typing import Any
from guideforge.config import Config
from guideforge.core.gpu import release_gpu_memory,device_info
from guideforge.core.hashing import load_style
from guideforge.paths import repo_root,ensure_data
from guideforge.platform_utils import atomic_text
from guideforge.providers.registry import get_provider
from guideforge.visual_utils import build_prompt,gen_size

def image_command(args: Any,config: Config,console: Any) -> int:
    root=repo_root();data=ensure_data(config)
    style,_=load_style(root/"style",getattr(args,"style",None) or config.style.active)
    prompt=args.prompt if args.action=="test" else "a geometric sculpture with warm light and cool shadows"
    scene={"visual":{"source":"generated_background","image_prompt":prompt}}
    prompt,negative=build_prompt(scene,style["visual.json"],config.images.source_prompt_prefix,config.images.negative_extra)
    output=data/"previews"/("image_setup.png" if args.action=="setup" else "image_test.png")
    output.parent.mkdir(parents=True,exist_ok=True)
    provider=get_provider("image",config.providers.image,**({"config":config,"root":root} if config.providers.image!="fake" else {}))
    before=len(list((data/"logs/image_calls").glob("*.json")))
    started=time.monotonic();status=0;error=""
    try:
        release_gpu_memory()
        width,height=gen_size(config.video.formats[0],config.images)
        reference_strength="medium"
        if getattr(args,"strength",None) is not None:
            reference_strength=min(("low","medium"),key=lambda name:abs(getattr(config.images,"strength_"+name)-args.strength))
        from guideforge.styles import effective_files
        references=[path for name,path in sorted(effective_files(root/'style',getattr(args,'style',None) or config.style.active).items()) if name.startswith('refs/')][:2]
        provider.generate(prompt,output,width=width,height=height,seed=getattr(args,"seed",0),reference=getattr(args,"reference",None),strength=getattr(args,"strength",None),negative=negative,steps=config.images.steps,variant=reference_strength+":0" if getattr(args,"reference",None) else "",**({'style_references':references} if config.providers.image=='codex_imagegen' else {}))
        if args.action=="setup" and config.providers.image!="codex_imagegen":
            depth=get_provider("depth",config.providers.depth,**({"config":config,"root":root} if config.providers.depth!="fake" else {}))
            depth.estimate(output,output.with_name("image_setup_depth.png"))
            for warning in getattr(depth,"warnings",[]):
                console.print("WARN: "+warning)
        console.print(f"Wrote {output}")
    except Exception as exc:
        error=str(exc);status=1
        console.print(f"Image generation unavailable: {error}")
        if config.providers.image=="codex_imagegen":
            console.print('Fallback: set providers.image to diffusers_local in config/local.json; run scripts/setup_mac.sh --with-local-images or scripts/setup_windows.ps1 -WithLocalImages. This downloads the optional large model when selected.')
        else:
            console.print("Install: python -m pip install torch torchvision; python -m pip install -r requirements-image.txt. For out-of-memory lower images.gen_vertical in config/local.json. See docs/GPU.md")
    finally:
        elapsed=time.monotonic()-started
        release_gpu_memory()
        records=sorted((data/"logs/image_calls").glob("*.json"))
        calls=[json.loads(p.read_text(encoding="utf-8")) for p in records[before:]]
        used=sum(bool(call.get("called")) for call in calls)
        device,vram=device_info()
        memory="shared/unified memory" if device=="mps" else f"{vram:.2f} GB"
        console.print(f"Seconds: {elapsed:.3f}; image calls: {used}; device: {device}; VRAM: {memory}")
        if args.action=="setup" and config.providers.image=="codex_imagegen":
            landed=calls[-1].get("found") if calls else None
            # Machine paths stay in runtime audit files; source documentation uses portable paths.
            location="./out.png in the isolated working directory" if landed and Path(landed).name=="out.png" else "$CODEX_HOME/generated_images" if landed else "No image was produced"
            report=["# Codex image generation","","Invocation (prompt on stdin, no model flag):","","```text","codex exec --skip-git-repo-check --sandbox workspace-write "+" ".join(config.llm.extra_args+["-"]),"```","",f"Status: {'passed' if status==0 else 'unavailable'}; seconds: {elapsed:.3f}; image quota charged: {used}.",f"Result discovery: {location}.",f"Saved output: {output.relative_to(root).as_posix()}.","Reference image: not used by setup; use images test --reference PATH --strength F to verify reference support.","The provider uses the saved Codex login and the imagegen skill. It never passes -m, and never downloads SDXL.",""]
            if error:
                report.extend(["This login/version could not finish the image-tool call. Inspect runtime logs/image_calls for the exact error and last stderr lines.","Optional fallback: providers.image=diffusers_local in config/local.json and setup with --with-local-images (macOS) or -WithLocalImages (Windows).",""])
            atomic_text(root/"docs/CODEX_IMAGEGEN.md","\n".join(report))
    return status
