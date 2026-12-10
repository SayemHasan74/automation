"""Portable paths, always rooted at the checkout."""
import re
from pathlib import Path
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from guideforge.config import Config
from guideforge.platform_utils import venv_executable

def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]

def sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 ._-]", "_", name).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError("Name must contain a safe character")
    # Device names are unsafe on every supported machine; use one portable policy.
    if cleaned.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1,10)], *[f"LPT{i}" for i in range(1,10)]}:
        cleaned = "_" + cleaned
    return cleaned

def venv_python(root: Path | None = None) -> Path:
    return venv_executable(root or repo_root())

def data_path(config: "Config", root: Path | None = None) -> Path:
    return (root or repo_root()) / config.app.data_dir

def ensure_data(config: "Config", root: Path | None = None) -> Path:
    path = data_path(config, root)
    for name in ["jobs", "downloads", "logs", "exports", "cache", "uploads"]:
        (path / name).mkdir(parents=True, exist_ok=True)
    return path
