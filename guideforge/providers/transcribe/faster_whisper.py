"""Cached Whisper models with automatic CUDA choice and safe CPU fallback."""
from __future__ import annotations
import logging
import threading
from pathlib import Path
from typing import Any
from guideforge.config import Config, get_config
from guideforge.paths import ensure_data
from guideforge.platform_utils import prepare_cuda_dlls
from guideforge.providers.base import Transcript, Segment, Word
from guideforge.providers.registry import register

# Explicitly authorized in Part 3: the loaded-model cache and its guard.
_models: dict[tuple[str,str,str,str,str], tuple[Any,list[object],str]] = {}
_model_lock = threading.Lock()


def release_model() -> None:
    with _model_lock:
        _models.clear()

from guideforge.core.gpu import register_releaser
register_releaser(release_model)

def cuda_count() -> int:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count()
    except Exception:
        return 0


def selection(config: Config, count: int | None = None) -> tuple[str,str,str]:
    cfg=config.transcribe
    device=("cuda" if (cuda_count() if count is None else count)>0 else "cpu") if cfg.device=="auto" else cfg.device
    compute=("float16" if device=="cuda" else "int8") if cfg.compute_type=="auto" else cfg.compute_type
    model=(cfg.gpu_model if device=="cuda" else cfg.cpu_model) if cfg.model=="auto" else cfg.model
    return model,device,compute


def create_model(name: str, device: str, compute: str, folder: Path) -> Any:
    from faster_whisper import WhisperModel
    return WhisperModel(name,device=device,compute_type=compute,download_root=str(folder))


@register("transcribe","faster_whisper")
class FasterWhisperTranscriber:
    def __init__(self, *, config: Config | None = None, root: Path | None = None, logger: logging.Logger | None = None) -> None:
        self.config=config or get_config()
        self.folder=ensure_data(self.config,root)/"cache/whisper"
        self.folder.mkdir(parents=True,exist_ok=True)
        self.logger=logger or logging.getLogger("guideforge.transcribe")

    def _model(self, cpu: bool = False) -> tuple[Any,str]:
        with _model_lock:
            handles=prepare_cuda_dlls()
            name,device,compute=(self.config.transcribe.cpu_model,"cpu","int8") if cpu else selection(self.config)
            key=(name,device,compute,str(self.folder),self.config.transcribe.cpu_model)
            if key not in _models:
                try:
                    loaded=create_model(name,device,compute,self.folder)
                except Exception as exc:
                    if device!="cuda":
                        raise
                    self.logger.warning("CUDA initialization failed: %s; falling back to cpu/int8; see docs/GPU.md",exc)
                    loaded=create_model(self.config.transcribe.cpu_model,"cpu","int8",self.folder)
                    device="cpu"
                _models[key]=(loaded,handles,device)
            loaded,_,actual=_models[key]
            return loaded,actual

    def _transcript(self, model: Any, media: Path, language: str | None) -> Transcript:
        cfg=self.config.transcribe
        segments,info=model.transcribe(str(media),word_timestamps=True,vad_filter=cfg.vad_filter,beam_size=cfg.beam_size,language=language or cfg.language or None)
        output: list[Segment]=[]
        words: list[Word]=[]
        for segment in segments:
            from guideforge.activity import progress
            total=getattr(info,'duration',0)
            if total:progress(percent=min(100,100*segment.end/total))
            output.append(Segment(round(segment.start*1000),round(segment.end*1000),segment.text.strip()))
            words.extend(Word(w.word.strip(),round(w.start*1000),round(w.end*1000)) for w in (segment.words or []) if w.word.strip())
        return Transcript(output,words,info.language,info.language_probability)

    def transcribe(self, media: Path, language: str | None = None) -> Transcript:
        model,device=self._model()
        try:
            return self._transcript(model,media,language)
        except Exception as exc:
            if device!="cuda":
                raise
            self.logger.warning("CUDA transcription failed: %s; falling back to cpu/int8; see docs/GPU.md",exc)
            model,_=self._model(cpu=True)
            return self._transcript(model,media,language)
