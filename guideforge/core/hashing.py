"""Stable JSON and full style-tree content fingerprints."""
import hashlib
import json
from pathlib import Path
from typing import Any

def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

def load_style(style_dir: Path, name: str = "default") -> tuple[dict[str, Any], str]:
    from guideforge.styles import effective_files
    files={relative:path.read_bytes().hex() for relative,path in sorted(effective_files(style_dir,name).items())}
    loaded: dict[str,Any]={}
    for relative,content in files.items():
        text=bytes.fromhex(content).decode('utf-8')
        loaded[relative]=json.loads(text) if relative.endswith('.json') else text
    return loaded,digest(files)


def stage_result_hash(folder: Path) -> str:
    """Fingerprint committed metadata and every declared output, freshly from disk."""
    raw=(folder/'result.json').read_bytes()
    hasher=hashlib.sha256(raw)
    result=json.loads(raw)
    for name, relative in sorted(result['files'].items()):
        path=Path(relative)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Stage output must be relative to its version folder')
        hasher.update(hashlib.sha256((folder/path).read_bytes()).digest())
    return hasher.hexdigest()
