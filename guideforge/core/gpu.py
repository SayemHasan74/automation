"""Explicit lifetime management shared by GPU-using stages and providers."""
import gc
from functools import lru_cache
from typing import Callable

@lru_cache(maxsize=1)
def releasers() -> list[Callable[[],None]]:
    return []

def register_releaser(fn: Callable[[],None]) -> None:
    if fn not in releasers():
        releasers().append(fn)

def release_gpu_memory() -> None:
    for fn in tuple(releasers()):
        fn()
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        if hasattr(torch,"mps") and torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except (ImportError,RuntimeError,AttributeError):
        pass

def device_for(torch: object, requested: str = "auto") -> str:
    if requested != "auto":
        return requested
    return "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"

def device_info() -> tuple[str,float]:
    try:
        import torch
        device=device_for(torch)
        if device=="cuda":
            props=torch.cuda.get_device_properties(0)
            return f"cuda: {props.name}",props.total_memory/(1024**3)
        return device,0.0
    except (ImportError,RuntimeError,AttributeError):
        return "unavailable",0.0
