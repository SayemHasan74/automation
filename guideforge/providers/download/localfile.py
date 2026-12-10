"""Copy or convert a local analysis source into the download cache."""
import shutil
from pathlib import Path
from guideforge.config import Config, get_config
from guideforge.errors import SourceError
from guideforge.media import probe, check_duration, tool
from guideforge.providers.base import DownloadResult
from guideforge.providers.download.cache import read_cache, write_cache
from guideforge.providers.registry import register
from guideforge.subprocess_utils import run_command


@register("download","localfile")
class LocalFileDownloader:
    def __init__(self, *, config: Config | None = None) -> None:
        self.config=config or get_config()

    def fetch(self, url: str, dest_dir: Path) -> DownloadResult:
        cached=read_cache(dest_dir)
        if cached:
            check_duration(cached.duration_s,self.config.download.max_duration_sec)
            return cached
        source=Path(url).expanduser().resolve()
        if not source.is_file():
            raise SourceError("Local source file does not exist")
        if source.stat().st_size>self.config.download.max_filesize_mb*1024*1024:
            raise SourceError("Local source exceeds download.max_filesize_mb")
        fields=probe(source)
        check_duration(fields["duration_s"],self.config.download.max_duration_sec)
        dest_dir.mkdir(parents=True,exist_ok=True)
        target=dest_dir/"source.mp4"
        if source.suffix.lower()==".mp4":
            shutil.copyfile(source,target)
        else:
            run_command([tool("ffmpeg"),"-y","-i",str(source),"-c:v","libx264","-c:a","aac",str(target)],timeout=self.config.download.max_duration_sec+120)
        result=DownloadResult(target,source.stem,"local",fields["duration_s"],{"description":"","view_count":None,"like_count":None,"upload_date":"","webpage_url":"","extractor":"localfile"})
        write_cache(result)
        return result
