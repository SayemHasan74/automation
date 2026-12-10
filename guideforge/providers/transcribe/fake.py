from pathlib import Path
from guideforge.providers.base import Transcript, Segment, Word

class FakeTranscriber:
    def transcribe(self, media: Path, language: str | None = None) -> Transcript:
        text="Plan your GTA route first use cover check maps and avoid detours"
        words=[Word(word,i*400,(i+1)*400) for i,word in enumerate(text.split())]
        return Transcript([Segment(0,4800,text)],words,language or "en",1.0)
