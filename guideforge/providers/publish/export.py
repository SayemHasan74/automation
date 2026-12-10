import json
import shutil
from dataclasses import asdict
from pathlib import Path
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.providers.base import PostPackage, PublishResult

class ExportPublisher:
    def __init__(self, export_dir: Path) -> None:
        self.export_dir = export_dir

    def publish(self, package: PostPackage, video: Path, cover: Path | None, mode: str) -> PublishResult:
        if mode != "export":
            raise ValueError("Export publisher supports export mode only")
        destination = self.export_dir / sanitize_name(package.platform)
        destination.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(video,destination / "final.mp4")
        if video.name=="video.mp4":shutil.copyfile(video,destination/"video.mp4")
        if cover:
            from PIL import Image
            with Image.open(cover) as image:image.convert("RGB").save(destination/"cover.jpg",quality=95)
        atomic_text(destination / "post.json",json.dumps(asdict(package),indent=2,ensure_ascii=False))
        from guideforge.packaging_checks import paste_text
        atomic_text(destination / "post.txt",paste_text(asdict(package)))
        return PublishResult("exported","","",f"Exported to {destination.name}")

class FakePublisher(ExportPublisher):
    """Fake publishing also writes local exports; it never posts remotely."""
