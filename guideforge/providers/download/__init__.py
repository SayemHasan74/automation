from pathlib import Path
from guideforge.providers.base import DownloadResult

class FakeDownloader:
    def fetch(self, url: str, dest_dir: Path) -> DownloadResult:
        dest_dir.mkdir(parents=True, exist_ok=True)
        path = dest_dir / "source.mp4"
        path.write_bytes(b"GuideForge Part 1 fake media; not playable video.\n")
        return DownloadResult(path,"GTA route guide","fake",45.0,{"description":"Plan a GTA route and use cover.","view_count":100,"like_count":10,"upload_date":"","webpage_url":url,"extractor":"fake","fake":True})
