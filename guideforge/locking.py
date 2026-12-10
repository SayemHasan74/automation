from contextlib import contextmanager
from collections.abc import Iterator
from pathlib import Path
from filelock import FileLock, Timeout
from guideforge.errors import GuideForgeError

@contextmanager
def pipeline_lock(data_dir: Path) -> Iterator[None]:
    try:
        with FileLock(data_dir / "run.lock", timeout=5):
            yield
    except Timeout as exc:
        raise GuideForgeError("Another pipeline run holds data/run.lock; waited 5 seconds. Try again after it finishes.") from exc

@contextmanager
def creation_lock(data_dir: Path) -> Iterator[None]:
    """Queue creation is serialized independently of long-running video work."""
    try:
        with FileLock(data_dir/'create.lock',timeout=5):yield
    except Timeout as exc:
        raise GuideForgeError('Another job is being created; try again in a moment.') from exc
