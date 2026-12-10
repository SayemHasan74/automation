"""Optional SDXL provider. Nothing is imported or downloaded until selected."""
import logging
import os
import threading
from pathlib import Path
from typing import Any
from PIL import Image
from guideforge.config import Config,get_config
from guideforge.core.gpu import device_for,register_releaser,release_gpu_memory
from guideforge.errors import ImageError,TransientError
from guideforge.paths import repo_root
from guideforge.providers.registry import register
from guideforge.visual_utils import cover_crop,is_flat

_pipelines: dict[tuple,tuple[Any,Any]] = {}
_lock=threading.RLock()

def release_model() -> None:
    with _lock:
        _pipelines.clear()
register_releaser(release_model)

@register("image","diffusers_local")
class DiffusersLocal:
    def __init__(self,*,config: Config | None = None,root: Path | None = None,logger: logging.Logger | None = None,**kwargs: Any) -> None:
        self.config=config or get_config();self.root=root or repo_root()
        self.logger=logger or logging.getLogger("guideforge.image")
        self.download_failures=0

    def _pipeline(self,force_float32: bool = False) -> tuple[Any,Any,Any]:
        cfg=self.config.images
        os.environ["HF_HOME"]=str((self.root/cfg.hf_cache).resolve())
        try:
            import torch
            from diffusers import StableDiffusionXLPipeline,AutoPipelineForImage2Image
        except ImportError as exc:
            raise ImageError("Image generation needs: pip install -r requirements-image.txt and torch. See docs/GPU.md") from exc
        device=device_for(torch,cfg.device)
        dtype=torch.float32 if force_float32 or cfg.dtype=="float32" or cfg.dtype=="auto" and device=="cpu" else torch.float16
        key=(cfg.model,device,str(dtype),cfg.cpu_offload,os.environ["HF_HOME"])
        if key not in _pipelines:
            try:
                text=StableDiffusionXLPipeline.from_pretrained(cfg.model,torch_dtype=dtype,use_safetensors=True)
                text.enable_vae_slicing()
                if device=="mps":
                    text.enable_attention_slicing()
                offload=cfg.cpu_offload=="true" or cfg.cpu_offload=="auto" and device=="cuda" and torch.cuda.get_device_properties(0).total_memory<10*1024**3
                if offload:
                    text.enable_model_cpu_offload()
                else:
                    text.to(device)
                img=AutoPipelineForImage2Image.from_pipe(text)
                _pipelines[key]=(text,img)
                self.download_failures=0
            except (OSError,ConnectionError) as exc:
                self.download_failures+=1
                message=f"Cannot load image model; Hugging Face cache: {os.environ['HF_HOME']}"
                if self.download_failures==1:
                    raise TransientError(message) from exc
                raise ImageError(message) from exc
        return *_pipelines[key],torch

    def generate(self,prompt: str,out_path: Path,*,width: int,height: int,seed: int | None = None,reference: Path | None = None,negative: str = "",strength: float | None = None,steps: int | None = None,variant: str = "") -> Path:
        cfg=self.config.images;width=max(8,width//8*8);height=max(8,height//8*8)
        flat_retried=False;oom_retried=False
        with _lock:
            while True:
                try:
                    text,img,torch=self._pipeline(flat_retried)
                    args={"prompt":prompt,"negative_prompt":negative,"num_inference_steps":steps or cfg.steps,"guidance_scale":cfg.guidance,"generator":torch.Generator(device="cpu").manual_seed(seed or 0)}
                    if reference:
                        with Image.open(reference) as opened:
                            args["image"]=cover_crop(opened.convert("RGB"),width,height)
                        args["strength"]=strength if strength is not None else cfg.strength_medium
                        image=img(**args).images[0]
                    else:
                        image=text(width=width,height=height,**args).images[0]
                    if is_flat(image):
                        if flat_retried:
                            raise ImageError("Image model produced a flat image after float32 retry")
                        self.logger.warning("Flat image; rebuilding with float32")
                        release_model();flat_retried=True;continue
                    out_path.parent.mkdir(parents=True,exist_ok=True);image.save(out_path,format="PNG")
                    return out_path
                except Exception as exc:
                    try:
                        import torch
                        oom=isinstance(exc,torch.cuda.OutOfMemoryError)
                    except ImportError:
                        oom=False
                    if not oom:
                        raise
                    release_model();release_gpu_memory()
                    if oom_retried:
                        raise ImageError("Out of GPU memory; lower images.gen_vertical in config/local.json") from exc
                    width=max(8,int(width*0.75)//8*8);height=max(8,int(height*0.75)//8*8);oom_retried=True
