"""Provider contracts; real integrations plug into these in later parts."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, Any

@dataclass
class LLMResult:
    text: str
    json: dict[str, Any] | None
    model_used: str
    usage: dict[str, Any]
@dataclass
class Segment:
    start_ms: int
    end_ms: int
    text: str
@dataclass
class Word:
    word: str
    start_ms: int
    end_ms: int
@dataclass
class Transcript:
    segments: list[Segment]
    words: list[Word]
    language: str | None = None
    language_probability: float | None = None
@dataclass
class TTSResult:
    audio_path: Path
    words: list[Word]
    duration_ms: int
@dataclass
class DownloadResult:
    video_path: Path
    title: str
    uploader: str
    duration_s: float
    meta: dict[str, Any]
@dataclass
class Candidate:
    url: str
    title: str
    score: float
    meta: dict[str, Any]
@dataclass
class PostPackage:
    platform: str
    title: str
    hook: str
    caption: str
    description: str
    keywords: list[str]
    hashtags: list[str]
    cover_text: str
    language: str
@dataclass
class PublishResult:
    status: str
    external_id: str
    url: str
    notes: str

class LLMProvider(Protocol):
    def complete(self, task: str, prompt: str, *, schema: dict | None = None, images: list[Path] | None = None, model: str | None = None, timeout: int | None = None, search: bool = False) -> LLMResult: ...
class Transcriber(Protocol):
    def transcribe(self, media: Path, language: str | None = None) -> Transcript: ...
class TTSProvider(Protocol):
    def synthesize(self, text: str, out_path: Path, *, voice: str, rate: str, pitch: str, volume: str = "+0%") -> TTSResult: ...
class ImageProvider(Protocol):
    def generate(self, prompt: str, out_path: Path, *, width: int, height: int, seed: int | None = None, reference: Path | None = None, negative: str = "", strength: float | None = None, steps: int | None = None, variant: str = "") -> Path: ...
class DepthEstimator(Protocol):
    def estimate(self, image: Path, out_path: Path) -> Path: ...
class Downloader(Protocol):
    def fetch(self, url: str, dest_dir: Path) -> DownloadResult: ...
class Discovery(Protocol):
    def find(self, limit: int) -> list[Candidate]: ...
class Publisher(Protocol):
    def publish(self, package: PostPackage, video: Path, cover: Path | None, mode: str) -> PublishResult: ...
