"""Explicit registration keeps stage ordering reviewable."""
from importlib import import_module
from guideforge.core.registry import StageRegistry

def register_stages(registry: StageRegistry) -> None:
    for name in ("ingest", "transcribe", "understand", "research_factcheck", "script", "scene_plan", "voice", "visuals", "render", "qc", "packaging", "review_gate", "publish"):
        import_module(f"guideforge.stages.{name}").register(registry)
