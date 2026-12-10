from typing import Any, Callable
from guideforge.errors import GuideForgeError

class RegisteredProvider:
    """Immutable class metadata enables decorators without a mutable global registry."""

class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[tuple[str,str], type] = {}

    def register(self, kind: str, name: str) -> Callable[[type], type]:
        def decorator(cls: type) -> type:
            self._providers[kind,name] = cls
            return cls
        return decorator

    def get_provider(self, kind: str, name: str, **kwargs: Any) -> Any:
        cls = self._providers.get((kind,name))
        if cls is None:
            available = ", ".join(sorted(n for k,n in self._providers if k==kind))
            raise GuideForgeError(f"Unknown {kind} provider '{name}'. Available: {available}")
        return cls(**kwargs)

def registry() -> ProviderRegistry:
    from guideforge.providers.llm.fake import FakeLLM
    from guideforge.providers.llm.codex_cli import CodexCLI
    from guideforge.providers.transcribe.fake import FakeTranscriber
    from guideforge.providers.tts.fake import FakeTTS
    from guideforge.providers.tts.edge_tts import EdgeTTS
    from guideforge.providers.image.fake import FakeImage
    from guideforge.providers.image.codex_imagegen import CodexImagegen
    from guideforge.providers.image.diffusers_local import DiffusersLocal
    from guideforge.providers.depth.fake import FakeDepth
    from guideforge.providers.depth.gradient import GradientDepth
    from guideforge.providers.depth.depth_anything import DepthAnything
    from guideforge.providers.download import FakeDownloader
    from guideforge.providers.download.ytdlp import YtdlpDownloader
    from guideforge.providers.download.localfile import LocalFileDownloader
    from guideforge.providers.transcribe.faster_whisper import FasterWhisperTranscriber
    from guideforge.providers.discovery import FakeDiscovery
    from guideforge.providers.publish.export import ExportPublisher, FakePublisher
    from guideforge.providers.publish.youtube import YouTubePublisher
    from guideforge.providers.publish.facebook import FacebookPublisher
    from guideforge.providers.publish.instagram import InstagramPublisher
    from guideforge.providers.publish.tiktok import TikTokPublisher
    from guideforge.providers.discovery.ytdlp_discovery import YtdlpDiscovery
    result = ProviderRegistry()
    for kind, cls in [("llm",FakeLLM),("transcribe",FakeTranscriber),("tts",FakeTTS),("image",FakeImage),("download",FakeDownloader),("discovery",FakeDiscovery),("publish",FakePublisher)]:
        result.register(kind,"fake")(cls)
    result.register("publish","export")(ExportPublisher)
    result.register("llm","codex_cli")(CodexCLI)
    result.register("tts","edge_tts")(EdgeTTS)
    for kind,name,cls in [("image","codex_imagegen",CodexImagegen),("image","diffusers_local",DiffusersLocal),("depth","fake",FakeDepth),("depth","gradient",GradientDepth),("depth","depth_anything",DepthAnything)]:
        result.register(kind,name)(cls)
    result.register("download","ytdlp")(YtdlpDownloader)
    result.register("download","localfile")(LocalFileDownloader)
    result.register("transcribe","faster_whisper")(FasterWhisperTranscriber)
    for cls in RegisteredProvider.__subclasses__():
        kind, name = cls.provider_registration
        result.register(kind,name)(cls)
    return result

def register(kind: str, name: str) -> Callable[[type], type]:
    # Attach immutable registration metadata; explicit registry instances own lookup state.
    def decorator(cls: type) -> type:
        return type(cls.__name__, (cls, RegisteredProvider), {"provider_registration": (kind,name), "__module__": cls.__module__})
    return decorator

def get_provider(kind: str, name: str, **kwargs: Any) -> Any:
    return registry().get_provider(kind,name,**kwargs)
