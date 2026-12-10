"""One persistent owner draft, backed by the migration's singleton row."""
import json
import sqlite3
from guideforge.db.repo import now
from guideforge.errors import GuideForgeError


def get_draft(db: sqlite3.Connection) -> dict | None:
    row=db.execute('SELECT * FROM drafts WHERE id=1').fetchone();return dict(row) if row else None

def start(db: sqlite3.Connection) -> None:
    with db:db.execute("INSERT OR REPLACE INTO drafts(id,source,source_kind,notes,script,style,model_override,files_json,updated_at) VALUES (1,'','','','','','','[]',?)",(now(),))

def set_fields(db: sqlite3.Connection,**fields: str) -> None:
    allowed={'source','source_kind','notes','script','style','model_override','files_json'}
    if set(fields)-allowed:raise GuideForgeError('Unknown draft field')
    if get_draft(db) is None:raise GuideForgeError('Start a draft with /new first')
    with db:
        for key,value in fields.items():db.execute(f'UPDATE drafts SET {key}=?,updated_at=? WHERE id=1',(value,now()))

def drop(db: sqlite3.Connection) -> None:
    with db:db.execute('DELETE FROM drafts WHERE id=1')
