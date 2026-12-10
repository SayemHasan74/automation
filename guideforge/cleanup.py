"""Delete only aged download-cache entries and stage-01 source media."""
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from guideforge.paths import sanitize_name


def cleanup_candidates(data: Path, db: sqlite3.Connection, older_than_days: int, *, now: datetime | None = None) -> list[Path]:
    if older_than_days<0:
        raise ValueError("older-than-days must be nonnegative")
    cutoff=(now or datetime.now(timezone.utc))-timedelta(days=older_than_days)
    rows=db.execute("SELECT id,source_key,created_at FROM jobs").fetchall()
    recent={sanitize_name(r['source_key']) for r in rows if datetime.fromisoformat(r['created_at'])>=cutoff}
    candidates=[]
    for entry in (data/'downloads').iterdir():
        if not entry.is_symlink() and entry.name not in recent and datetime.fromtimestamp(entry.stat().st_mtime,timezone.utc)<cutoff:
            candidates.append(entry)
    for row in rows:
        if datetime.fromisoformat(row['created_at'])<cutoff:
            for folder in (data/'jobs'/row['id']/'01_ingest').glob('v*'):
                for name in ('source.mp4','audio.wav'):
                    path=folder/name
                    if path.is_file() and not path.is_symlink():
                        candidates.append(path)
    for entry in [*(data/'cache/stylefrom').glob('*'),*(data/'uploads').glob('*')]:
        if not entry.is_symlink() and datetime.fromtimestamp(entry.stat().st_mtime,timezone.utc)<cutoff:
            candidates.append(entry)
    return sorted(candidates)


def path_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file() and not p.is_symlink()) if path.is_dir() else path.stat().st_size


def cleanup(data: Path, db: sqlite3.Connection, days: int, *, dry_run: bool) -> tuple[list[Path],int]:
    files=cleanup_candidates(data,db,days)
    size=sum(path_size(path) for path in files)
    if not dry_run:
        for path in files:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    return files,size
