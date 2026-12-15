"""Deterministic image, prompt and cache helpers; no tools or models."""
import hashlib
import json
import re
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image,ImageOps,ImageDraw

def dhash(image: Path | Image.Image, hash_size: int = 8) -> int:
    if isinstance(image,Path):
        with Image.open(image) as opened:
            return dhash(opened,hash_size)
    pixels=np.asarray(image.convert("L").resize((hash_size+1,hash_size),Image.Resampling.LANCZOS))
    result=0
    for bit in (pixels[:,1:]>pixels[:,:-1]).flat:
        result=(result<<1)|int(bit)
    return result

def hamming(a: int,b: int) -> int:
    return (a^b).bit_count()

def cover_crop(image: Image.Image,width: int,height: int) -> Image.Image:
    return ImageOps.fit(image,(width,height),method=Image.Resampling.LANCZOS,centering=(0.5,0.5))

def seed_for(job_id: str,scene_id: str,attempt: int = 0) -> int:
    return int(hashlib.sha256(f"{job_id}:{scene_id}:{attempt}".encode("utf-8")).hexdigest()[:8],16)

def strength_for(reference_strength: str,attempt: int,images: Any = None) -> float:
    if images is None:
        from guideforge.config import get_config
        images=get_config().images
    return min(getattr(images,"strength_"+reference_strength)+attempt*images.strength_step,images.strength_max)

def gen_size(video_format: str,images: Any = None) -> tuple[int,int]:
    if images is None:
        from guideforge.config import get_config
        images=get_config().images
    return tuple(getattr(images,"gen_"+video_format))

def clean_prompt(value: str) -> str:
    return re.sub(r"\s+"," ",re.sub(r"\s*,(?:\s*,)*\s*",", ",value)).strip(" ,")

def build_prompt(scene: dict,visual_style: dict,source_prefix: dict[str,str],negative_extra: str | None = None) -> tuple[str,str]:
    if negative_extra is None:
        from guideforge.config import get_config
        negative_extra=get_config().images.negative_extra
    style=visual_style.get("image_style",{})
    visual=scene["visual"]
    return clean_prompt(source_prefix.get(visual["source"],"")+visual["image_prompt"]+", "+style.get("look","")),clean_prompt(style.get("avoid","")+", "+negative_extra+", "+", ".join(visual_style.get("image_avoid",["generic stock-photo look","plastic skin","random text or logos","extra fingers","over-smoothed 3D render","watermarks"])))

def is_flat(image: Path | Image.Image) -> bool:
    if isinstance(image,Path):
        with Image.open(image) as opened:
            return is_flat(opened)
    return float(np.asarray(image.convert("RGB"),dtype=np.float32).std())<3.0

def image_cache_key(provider: str,model: str,prompt: str,negative: str,seed: int,size: tuple[int,int],strength: float | None,steps: int,reference: Path | None = None,variant: str = "",style_references: list[Path] | None = None) -> str:
    ref=hashlib.sha256(reference.read_bytes()).hexdigest() if reference else None
    return hashlib.sha256(json.dumps([provider,model,prompt,negative,seed,size,strength,steps,ref,variant,[hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(style_references or [])[:2]]],ensure_ascii=False).encode("utf-8")).hexdigest()

def contact_sheet(images: list[Path],labels: list[str],out_path: Path) -> Path:
    sheet=Image.new("RGB",(1080,max(1,(len(images)+3)//4)*480),"#181818")
    draw=ImageDraw.Draw(sheet)
    for i,(path,label) in enumerate(zip(images,labels)):
        with Image.open(path) as image:
            sheet.paste(cover_crop(image.convert("RGB"),270,480),(i%4*270,i//4*480))
        draw.rectangle((i%4*270,i//4*480,i%4*270+269,i//4*480+22),fill="black")
        draw.text((i%4*270+6,i//4*480+5),label,fill="white")
    sheet.save(out_path,format="JPEG",quality=85)
    return out_path
