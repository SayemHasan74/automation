"""Download cache metadata shared by network and local sources."""
import json
from dataclasses import asdict
from pathlib import Path
from guideforge.providers.base import DownloadResult
from guideforge.platform_utils import atomic_text


def read_cache(folder: Path) -> DownloadResult | None:
    media, metadata = folder/"source.mp4", folder/"download.json"
    if media.is_file() and metadata.is_file():
        try:
            data=json.loads(metadata.read_text(encoding="utf-8"))
            return DownloadResult(media,data["title"],data["uploader"],data["duration_s"],data["meta"])
        except (ValueError,KeyError):
            pass
    return None


def write_cache(result: DownloadResult) -> None:
    data=asdict(result)
    data["video_path"]="source.mp4"
    atomic_text(result.video_path.parent/"download.json",json.dumps(data,indent=2,ensure_ascii=False))
