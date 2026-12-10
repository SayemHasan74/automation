"""Lazy Depth Anything adapter; unavailable models degrade to gradient depth."""
import logging
import os
import threading
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image
from guideforge.config import Config,get_config
from guideforge.core.gpu import device_for,register_releaser
from guideforge.paths import repo_root
from guideforge.providers.depth.gradient import GradientDepth
from guideforge.providers.registry import register

_models: dict[tuple[str,str,str],Any] = {}
_lock=threading.Lock()

def release_model() -> None:
    with _lock:
        _models.clear()
register_releaser(release_model)

def near_white(values: np.ndarray) -> np.ndarray:
    values=np.asarray(values,dtype=np.float32)
    span=float(values.max()-values.min())
    return ((values-values.min())/span*255).astype(np.uint8) if span else np.zeros(values.shape,dtype=np.uint8)

@register("depth","depth_anything")
class DepthAnything:
    def __init__(self,*,config: Config | None = None,root: Path | None = None,logger: logging.Logger | None = None,**kwargs: Any) -> None:
        self.config=config or get_config();self.root=root or repo_root()
        self.logger=logger or logging.getLogger("guideforge.depth");self.warnings: list[str]=[]

    def estimate(self,image: Path,out_path: Path) -> Path:
        self.warnings=[]
        try:
            os.environ["HF_HOME"]=str((self.root/self.config.images.hf_cache).resolve())
            import torch
            from transformers import pipeline
            device=device_for(torch,self.config.images.device)
            key=(self.config.images.depth_model,device,os.environ["HF_HOME"])
            with _lock:
                if key not in _models:
                    _models[key]=pipeline("depth-estimation",model=key[0],device=device)
                with Image.open(image) as opened:
                    original=opened.convert("RGB")
                    prediction=_models[key](original)["predicted_depth"]
                    if hasattr(prediction,"detach"):
                        prediction=prediction.detach().cpu().numpy()
                    values=near_white(np.asarray(prediction).squeeze())
                    depth=Image.fromarray(values).resize(original.size,Image.Resampling.BILINEAR)
                    out_path.parent.mkdir(parents=True,exist_ok=True);depth.save(out_path)
            return out_path
        except Exception:
            release_model()
            self.warnings=["depth model unavailable, used gradient depth"]
            self.logger.warning(self.warnings[0])
            return GradientDepth().estimate(image,out_path)
