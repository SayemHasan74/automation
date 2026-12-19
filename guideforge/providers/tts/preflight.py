"""Explicit download and health inspection for the local Piper voice."""
from pathlib import Path
from typing import Any
from guideforge.paths import repo_root
from guideforge.providers.tts.backends import LocalBackend


def status(config: Any) -> dict:
    backend = LocalBackend(config, repo_root())
    try:
        path = backend.model_path()
        return {"backend": "piper", "available": True, "path": str(path)}
    except Exception as exc:
        return {"backend": "piper", "available": False, "error": str(exc)}


def prepare(config: Any) -> dict:
    from huggingface_hub import hf_hub_download
    root = repo_root()
    path = root / config.tts.model_path
    path.parent.mkdir(parents=True, exist_ok=True)
    for filename in (path.name, path.name + ".json"):
        target = path.parent / filename
        if target.is_file():
            continue
        downloaded = Path(hf_hub_download(
            repo_id="rhasspy/piper-voices",
            filename="en/en_GB/vctk/medium/" + filename,
        ))
        import shutil
        shutil.copyfile(downloaded, target)
    backend = LocalBackend(config, root)
    backend.generate("Voice preflight complete.", config.tts.voice, config.tts.instruct)
    return {**status(config), "loaded": True}
