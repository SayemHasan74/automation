from pathlib import Path
import numpy as np
from PIL import Image
from guideforge.providers.registry import register

@register("depth","fake")
class FakeDepth:
    def estimate(self,image: Path,out_path: Path) -> Path:
        with Image.open(image) as opened:
            width,height=opened.size
        y,x=np.ogrid[-1:1:complex(height),-1:1:complex(width)]
        array=(np.clip(1-np.sqrt(x*x+y*y),0,1)*255).astype(np.uint8)
        out_path.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(array).save(out_path)
        return out_path
