"""Offline Piper speech synthesis."""
from pathlib import Path
import json
from typing import Any
import numpy as np
from guideforge.errors import TTSError


class LocalBackend:
    name = "piper"

    def __init__(self, config: Any, root: Path) -> None:
        self.config = config
        self.root = root
        self.model: Any = None
        self.speakers: dict[str, int] = {}

    def model_path(self) -> Path:
        path = self.root / self.config.tts.model_path
        if not path.is_file() or not Path(str(path) + ".json").is_file():
            raise TTSError("Piper voice is missing. Run: python run.py voices prepare")
        return path

    def load(self) -> None:
        if self.model is None:
            from piper_tts import PiperVoice
            path = self.model_path()
            self.speakers = json.loads(Path(str(path) + ".json").read_text(encoding="utf-8"))["speaker_id_map"]
            self.model = PiperVoice.load(path, use_cuda=False)

    def generate(self, text: str, speaker: str, instruct: str, fallback: bool = False) -> tuple[np.ndarray, int]:
        self.load()
        from piper_tts import SynthesisConfig
        if speaker not in self.speakers:
            raise TTSError(f"Unknown VCTK speaker: {speaker}")
        chunks = list(self.model.synthesize(text, SynthesisConfig(speaker_id=self.speakers[speaker])))
        if not chunks:
            raise TTSError("Piper returned no audio")
        return np.concatenate([chunk.audio_float_array for chunk in chunks]), chunks[0].sample_rate
