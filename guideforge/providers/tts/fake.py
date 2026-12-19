"""Real silent WAVs and deterministic evenly spaced offline word timings."""
from pathlib import Path
from guideforge.config import Config,get_config
from guideforge.pcm import write_wave,silence
from guideforge.providers.base import TTSResult,Word

class FakeTTS:
    def __init__(self, *, config: Config | None = None) -> None:
        self.config=config or get_config()

    def synthesize(self, text: str, out_path: Path, *, voice: str, rate: str = '+0%', pitch: str = '+0Hz', volume: str = '+0%', instruct: str = '') -> TTSResult:
        tokens=text.split();duration=round(max(1200,len(tokens)*350)/max(.1,1+int(rate.rstrip('%'))/100))
        words=[Word(word,round(i*duration/len(tokens)),round((i+1)*duration/len(tokens))) for i,word in enumerate(tokens)]
        write_wave(out_path,silence(duration,self.config.tts.sample_rate),self.config.tts.sample_rate)
        return TTSResult(out_path,words,duration)
