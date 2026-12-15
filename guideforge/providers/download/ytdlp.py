"""yt-dlp Python API downloader, with bounded downloads and local reuse."""
import logging
import re
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from guideforge.config import Config, get_config, redact
from guideforge.errors import SourceError, TransientError
from guideforge.media import check_duration
from guideforge.providers.base import DownloadResult
from guideforge.providers.download.cache import read_cache, write_cache
from guideforge.providers.registry import register


def map_download_error(message: str, url: str) -> SourceError | TransientError:
    text=message.lower()
    host=(urlsplit(url).hostname or "").lower()
    login=any(x in text for x in ("login", "log in", "sign in", "private", "cookies", "not a bot"))
    if login:
        if any(host==site or host.endswith("."+site) for site in ("instagram.com","facebook.com","tiktok.com")):
            return SourceError("This site needs a login. Set download.cookies_file (a cookies.txt exported from your browser) or download.cookies_from_browser in config/local.json, or send me the video file instead.")
        return SourceError("This source needs a login. Configure download.cookies_file or send the video file instead.")
    if any(x in text for x in ("429", "rate limit", "too many requests")):
        return SourceError("The source is rate-limited. Try later or send the video file instead.")
    if re.search(r"\b5\d\d\b",text) or any(x in text for x in ("timeout","timed out","network","connection","temporary failure","remote end closed")):
        return TransientError("Network or server failure while downloading the source; try again.")
    if any(x in text for x in ("unavailable", "no video", "empty", "not found", "removed", "unsupported url")):
        return SourceError("The source is unavailable or contains no downloadable video.")
    if "download.max_" in text:
        return SourceError(str(redact(message)))
    return SourceError("Could not download this source: "+str(redact(message))[:500])


class DownloadLogger:
    def __init__(self, logger: logging.Logger) -> None:
        self.logger=logger
    def debug(self, message: str) -> None:
        from guideforge.terminal import tool_line
        tool_line("yt-dlp:out",message)
        if not message.startswith("[debug]"):
            self.logger.info("%s",redact(message))
    def warning(self, message: str) -> None:
        from guideforge.terminal import tool_line
        tool_line("yt-dlp:err",message)
        from guideforge.activity import current,emit
        runtime=current()
        if runtime:emit(runtime.job_id,'warning',message=message,level='warning')
        self.logger.warning("%s",redact(message))
    def error(self, message: str) -> None:
        # The mapped exception gives the user a safe, actionable error.
        self.logger.debug("yt-dlp reported a source error")


@register("download","ytdlp")
class YtdlpDownloader:
    def __init__(self, *, config: Config | None = None, root: Path | None = None, logger: logging.Logger | None = None) -> None:
        from guideforge.paths import repo_root
        self.config=config or get_config()
        self.root=root or repo_root()
        self.logger=logger or logging.getLogger("guideforge.download")

    def fetch(self, url: str, dest_dir: Path) -> DownloadResult:
        cached=read_cache(dest_dir)
        if cached:
            check_duration(cached.duration_s,self.config.download.max_duration_sec)
            return cached
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
        cfg=self.config.download
        ffmpeg=shutil.which("ffmpeg")
        if ffmpeg is None:
            raise SourceError("ffmpeg is required. Run python run.py doctor")
        dest_dir.mkdir(parents=True,exist_ok=True)
        def reject(info: dict[str,Any], *, incomplete: bool = False) -> str | None:
            if (info.get("duration") or 0)>cfg.max_duration_sec:
                return f"Source exceeds download.max_duration_sec={cfg.max_duration_sec}"
            return None
        def progress_hook(update: dict) -> None:
            from guideforge.activity import progress
            total=update.get('total_bytes') or update.get('total_bytes_estimate')
            if total:progress(percent=min(100,100*update.get('downloaded_bytes',0)/total))
        options: dict[str,Any]={"format":cfg.format,"noplaylist":True,"retries":cfg.retries,"socket_timeout":cfg.socket_timeout_sec,"merge_output_format":"mp4","outtmpl":str(dest_dir/"source.%(ext)s"),"writeinfojson":False,"quiet":True,"no_warnings":False,"logger":DownloadLogger(self.logger),"max_filesize":cfg.max_filesize_mb*1024*1024,"ffmpeg_location":str(Path(ffmpeg).parent),"match_filter":reject}
        options["progress_hooks"]=[progress_hook]
        if cfg.cookies_file:
            options["cookiefile"]=str(self.root/Path(cfg.cookies_file).expanduser())
        elif cfg.cookies_from_browser:
            options["cookiesfrombrowser"]=(cfg.cookies_from_browser,)
        try:
            with YoutubeDL(options) as downloader:
                info=downloader.extract_info(url,download=True)
            if not info:
                raise SourceError("Source contains no downloadable video")
            duration=float(info.get("duration") or 0)
            if duration>cfg.max_duration_sec:
                check_duration(duration,cfg.max_duration_sec)
            video=dest_dir/"source.mp4"
            if not video.is_file():
                # A single-stream fallback can keep its original container; normalize it.
                candidates=[p for p in dest_dir.glob("source.*") if p.suffix not in {".part",".ytdl",".json"}]
                if not candidates:
                    raise SourceError("No media was downloaded; check download.max_filesize_mb or source availability")
                from guideforge.subprocess_utils import run_command
                run_command([ffmpeg,"-y","-i",str(candidates[0]),"-c:v","libx264","-c:a","aac",str(video)],timeout=cfg.max_duration_sec+120)
            if video.stat().st_size>cfg.max_filesize_mb*1024*1024:
                video.unlink()
                raise SourceError(f"Source exceeds download.max_filesize_mb={cfg.max_filesize_mb}")
            if duration<=0:
                from guideforge.media import probe
                duration=probe(video)["duration_s"]
            check_duration(duration,cfg.max_duration_sec)
            meta={key:info.get(key) for key in ("view_count","like_count","upload_date","webpage_url","extractor")}
            meta["description"]=str(info.get("description") or "")[:2000]
            result=DownloadResult(video,str(info.get("title") or ""),str(info.get("uploader") or ""),duration,meta)
            write_cache(result)
            return result
        except DownloadError as exc:
            raise map_download_error(str(exc),url) from exc
