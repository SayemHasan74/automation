"""Shared analysis-only ffmpeg operations and probe parsing."""
import json
import shutil
from fractions import Fraction
from pathlib import Path
from typing import Any
from guideforge.errors import SourceError,ToolError
from guideforge.subprocess_utils import run_command


def tool(name: str) -> str:
    executable = shutil.which(name)
    if executable is None:
        raise SourceError(f"{name} is missing. Run python run.py doctor for the install command")
    return executable


def probe(media: Path) -> dict[str, Any]:
    result = run_command([tool("ffprobe"),"-v","error","-print_format","json","-show_streams","-show_format",str(media)],timeout=60)
    payload = json.loads(result.stdout)
    video = next((s for s in payload.get("streams",[]) if s.get("codec_type")=="video" and not s.get("disposition",{}).get("attached_pic")),None)
    if video is None:
        raise SourceError("Source has no video stream")
    try:
        fps = float(Fraction(video.get("r_frame_rate","0/1")))
    except (ValueError,ZeroDivisionError):
        fps = 0.0
    duration=0.0
    for value in (video.get('duration'),payload.get('format',{}).get('duration')):
        try:duration=float(value)
        except (TypeError,ValueError):continue
        if duration>0:break
    return {"width":int(video.get("width",0)),"height":int(video.get("height",0)),"fps":fps,"duration_s":duration,"has_audio":any(s.get("codec_type")=="audio" for s in payload.get("streams",[])),"video_codec":video.get("codec_name","")}


def check_duration(duration: float, maximum: int) -> None:
    if duration<=0:
        raise SourceError("Source duration must be greater than zero")
    if duration>maximum:
        raise SourceError(f"Source duration {duration:.1f}s exceeds download.max_duration_sec={maximum}")


def extract_frame(source: Path, timestamp: float, target: Path) -> None:
    target.parent.mkdir(parents=True,exist_ok=True)
    run_command([tool("ffmpeg"),"-y","-ss",f"{timestamp:.6f}","-i",str(source),"-frames:v","1","-threads:v","1","-q:v","2","-update","1",str(target)],timeout=60)
    if not target.is_file() or not target.stat().st_size:raise ToolError(f'No video frame was available at {timestamp:.3f}s')
