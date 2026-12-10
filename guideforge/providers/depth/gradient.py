from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image
from guideforge.providers.registry import register

@register("depth","gradient")
class GradientDepth:
    def __init__(self, **kwargs: Any) -> None:
        pass

    def estimate(self,image: Path,out_path: Path) -> Path:
        with Image.open(image) as opened:
            width,height=opened.size
        array=np.tile(np.linspace(0,255,height,dtype=np.uint8)[:,None],(1,width))
        out_path.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(array).save(out_path)
        return out_path
