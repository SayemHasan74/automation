"""Small parameterized database operations, without an ORM."""
import sqlite3
from contextlib import contextmanager
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any
from guideforge.errors import GuideForgeError

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

@contextmanager
def transaction(db: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise

def get_job(db: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise GuideForgeError(f"Unknown job: {job_id}")
    return row

def set_status(db: sqlite3.Connection, job_id: str, status: str, stage: str | None = None, error: str | None = None) -> None:
    with db:
        db.execute("UPDATE jobs SET status=?,current_stage=COALESCE(?,current_stage),updated_at=?,error=? WHERE id=?", (status,stage,now(),error,job_id))

def source_used(db: sqlite3.Connection, source_key: str) -> bool:
    return db.execute("SELECT 1 FROM jobs WHERE source_key=? UNION SELECT 1 FROM seen_sources WHERE source_key=? LIMIT 1", (source_key,source_key)).fetchone() is not None

def list_jobs(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute("SELECT * FROM jobs ORDER BY created_at DESC")]

def approve_job(db: sqlite3.Connection, job_id: str) -> None:
    if get_job(db,job_id)["status"] != "awaiting_review":
        raise GuideForgeError("Only a job awaiting review can be approved")
    set_status(db,job_id,"approved")
