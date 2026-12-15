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
        if relative.startswith('refs/'):
            loaded[relative]=content
            continue
        text=bytes.fromhex(content).decode('utf-8')
        loaded[relative]=json.loads(text) if relative.endswith('.json') else text
    if 'topic.json' not in loaded:
        from guideforge.style_profiles import default_topic
        loaded['topic.json']=default_topic()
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


def primary_content_hash(folder: Path,stage: str) -> str:
    from guideforge.changes import primary
    result=json.loads((folder/'result.json').read_text(encoding='utf-8'))
    if stage in {'script','scene_plan','voice','visuals','render','packaging'}:
        value=primary(folder,stage)
        if stage=='voice':value={**value,'timeline':hashlib.sha256((folder/'timeline.json').read_bytes()).hexdigest() if (folder/'timeline.json').exists() else None,'words':hashlib.sha256((folder/'words.json').read_bytes()).hexdigest() if (folder/'words.json').exists() else None}
        return digest(value)
    # Only bytes of declared files, never paths, row versions, timing or audit metadata.
    outputs=[hashlib.sha256((folder/relative).read_bytes()).hexdigest() for name,relative in sorted(result.get('files',{}).items()) if name not in {'summary','sheet'} and not name.endswith('_meta')]
    return digest(outputs if outputs else result.get('data',{}))
