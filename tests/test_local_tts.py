"""Focused checks for the local Piper adapter and speech recovery."""
from types import SimpleNamespace
import numpy as np
from guideforge.config import get_config
from guideforge.providers.tts.backends import LocalBackend
from guideforge.providers.tts.local import migrate_voice, split_for_recovery


def test_piper_adapter_uses_local_model(tmp_path):
    cfg=get_config().model_copy(deep=True)
    cfg.tts.model_path="voice.onnx"
    model=tmp_path/"voice.onnx"
    model.touch()
    (tmp_path/"voice.onnx.json").touch()
    backend=LocalBackend(cfg,tmp_path)
    backend.model=SimpleNamespace(synthesize=lambda text, config: [SimpleNamespace(audio_float_array=np.ones(10),sample_rate=22050)])
    backend.speakers={"p237":102}
    assert backend.model_path()==model
    audio,rate=backend.generate("Hello.","p237","")
    assert len(audio)==10 and rate==22050


def test_saved_voice_migrates():
    assert migrate_voice("Ryan")=="p237"


def test_recovery_preserves_words():
    text="Today I will show you where to find the car."
    parts=split_for_recovery(text)
    assert parts and " ".join(parts)==text
