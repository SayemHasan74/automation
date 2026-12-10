"""SQLite connection setup and transactional, ordered migrations."""
import sqlite3
from pathlib import Path

def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db

def migrate(db: sqlite3.Connection) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version TEXT PRIMARY KEY, applied_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.commit()
    for path in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
        db.execute("BEGIN IMMEDIATE")
        try:
            if not db.execute("SELECT 1 FROM schema_migrations WHERE version=?", (path.name,)).fetchone():
                for statement in path.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        db.execute(statement)
                db.execute("INSERT INTO schema_migrations(version) VALUES (?)", (path.name,))
            db.commit()
        except Exception:
            db.rollback()
            raise
