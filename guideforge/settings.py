"""Validated machine-local edits shared by CLI and Telegram."""
import json
from pathlib import Path
from guideforge.config import Config,merge,get_config
from guideforge.paths import repo_root
from guideforge.platform_utils import atomic_text


def set_local(update: dict, *, root: Path | None = None) -> None:
    root=root or repo_root();path=root/'config/local.json';old=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    result=merge(old,update);defaults=json.loads((root/'config/default.json').read_text(encoding='utf-8'));Config.model_validate(merge(defaults,result))
    atomic_text(path,json.dumps(result,indent=2,ensure_ascii=False)+'\n');get_config.cache_clear()
