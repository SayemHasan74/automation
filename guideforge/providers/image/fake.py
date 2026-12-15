"""Small deterministic gradients make offline scenes distinguishable."""
import hashlib
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image,ImageDraw

class FakeImage:
    def generate(self,prompt: str,out_path: Path,*,width: int,height: int,seed: int | None = None,reference: Path | None = None,**kwargs: Any) -> Path:
        key=hashlib.sha256((prompt+str(seed)).encode("utf-8")).digest()
        x=np.linspace(0,1,width)[None,:];y=np.linspace(0,1,height)[:,None]
        pixels=np.empty((height,width,3),dtype=np.uint8)
        for channel in range(3):
            pixels[:,:,channel]=((x*(key[channel]+80)+y*(key[channel+3]+80))%256).astype(np.uint8)
        image=Image.fromarray(pixels)
        ImageDraw.Draw(image).text((8,8),prompt[:20],fill="white")
        out_path.parent.mkdir(parents=True,exist_ok=True);image.save(out_path,format="PNG")
        return out_path
