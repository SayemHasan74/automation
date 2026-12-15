"""Durable human events, scoped routing and bounded progress; safe for the pipeline."""
import json
import logging
import sqlite3
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass,field
from pathlib import Path
from typing import Any,Iterator
from filelock import FileLock
from guideforge.config import Config,get_config,redact
from guideforge.paths import ensure_data,repo_root,sanitize_name
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import now
from guideforge.humanize import render,duration

@dataclass
class Runtime:
    config: Config
    root: Path
    job_id: str | None = None
    stage: str | None = None
    run_id: int | None = None
    terminal_ring: Any = None
    ring_lock: Any = field(default_factory=threading.RLock)

_current: ContextVar[Runtime | None]=ContextVar('guideforge_runtime',default=None)


def current() -> Runtime | None:return _current.get()

@contextmanager
def scope(config: Config,root: Path,job_id: str | None = None) -> Iterator[Runtime]:
    parent=current();runtime=Runtime(config,root,job_id)
    if parent and parent.job_id==job_id and parent.terminal_ring is not None:runtime.terminal_ring=parent.terminal_ring;runtime.ring_lock=parent.ring_lock
    token=_current.set(runtime)
    try:yield runtime
    finally:_current.reset(token)


def database(config: Config,root: Path) -> sqlite3.Connection:
    db=connect(ensure_data(config,root)/'guideforge.db');db.execute('PRAGMA busy_timeout=100');migrate(db);return db


def emit(job_id: str | None,kind: str,message: str | None = None,stage: str | None = None,level: str = 'info',key: str | None = None,data: dict | None = None, *, config: Config | None = None,root: Path | None = None) -> dict | None:
    runtime=current();config=config or (runtime.config if runtime else get_config());root=root or (runtime.root if runtime else repo_root());stage=stage or (runtime.stage if runtime else None);payload=dict(data or {});payload.setdefault('stage_label',(stage or 'Step').replace('_',' ').capitalize())
    try:
        if job_id and sanitize_name(job_id)!=job_id:return None
        catalog_file=root/config.activity.messages_file;catalog=json.loads(catalog_file.read_text(encoding='utf-8')) if catalog_file.exists() else {}
        text=str(redact(message if message is not None else render(catalog,kind,payload,stage)))
        if level not in {'info','success','warning','error'}:level='info'
        stamp=now();safe=redact(payload);replace=bool(key)
        for attempt in range(3):
            db=None
            try:
                db=database(config,root)
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    if key:
                        old=db.execute('SELECT ts,data_json FROM events WHERE job_id IS ? AND key=? ORDER BY id DESC LIMIT 1',(job_id,key)).fetchone()
                        if old:
                            previous=json.loads(old['data_json'] or '{}');signature=lambda d:[d.get(k) for k in ('percent','i','n','what')]
                            from datetime import datetime
                            elapsed=(datetime.fromisoformat(stamp)-datetime.fromisoformat(old['ts'])).total_seconds()*1000
                            if signature(previous)==signature(safe) or elapsed<config.activity.progress_min_interval_ms:return None
                    cursor=db.execute('INSERT INTO events(job_id,ts,stage,level,kind,key,message,data_json) VALUES (?,?,?,?,?,?,?,?)',(job_id,stamp,stage,level,kind,key,text,json.dumps(safe,ensure_ascii=False)))
                event={'id':cursor.lastrowid,'ts':stamp,'job_id':job_id,'stage':stage,'level':level,'kind':kind,'key':key,'replace':replace,'message':text,'data':safe}
                path=ensure_data(config,root)/('jobs/'+job_id+'/activity.jsonl' if job_id else 'logs/activity.jsonl');path.parent.mkdir(parents=True,exist_ok=True)
                with FileLock(str(path)+'.lock',timeout=1):
                    with path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(event,ensure_ascii=False)+'\n')
                from guideforge.terminal import write
                write(ensure_data(config,root)/('jobs/'+job_id+'/terminal.log' if job_id else 'logs/app.log'),'app',text,config=config,level=level,marker=not key)
                return event
            except sqlite3.OperationalError:
                if attempt==2:raise
                time.sleep(.025*(attempt+1))
            finally:
                if db:db.close()
    except Exception:logging.getLogger('guideforge.activity').warning('Could not save activity; work continues')
    return None


def events(job_id: str | None = None,after: int = 0,limit: int = 1000, *, config: Config | None = None,root: Path | None = None,global_feed: bool = False) -> list[dict]:
    cfg=config or get_config();base=root or repo_root();db=database(cfg,base)
    try:
        clause='' if global_feed else ' AND job_id IS ?';args=(after,) if global_feed else (after,job_id)
        rows=db.execute('SELECT * FROM events WHERE id>?'+clause+' ORDER BY id LIMIT ?',(*args,max(1,min(limit,10000)))).fetchall()
        return [{**dict(row),'replace':bool(row['key']),'data':json.loads(row['data_json'] or '{}')} for row in rows]
    finally:db.close()


def latest(job_id: str, *, config: Config,root: Path,limit: int = 1) -> list[dict]:
    db=database(config,root)
    try:
        rows=db.execute('SELECT * FROM events WHERE job_id=? ORDER BY id DESC LIMIT ?',(job_id,limit)).fetchall();return [dict(row) for row in reversed(rows)]
    finally:db.close()

@contextmanager
def heartbeat(job_id: str | None,stage: str | None,what: str) -> Iterator[None]:
    runtime=current();stopped=threading.Event();started=time.monotonic()
    def worker() -> None:
        if not runtime:return
        while not stopped.wait(runtime.config.activity.heartbeat_after_sec):
            emit(job_id,'waiting',stage=stage,key='waiting:'+str(stage),data={'what':what,'elapsed':duration(time.monotonic()-started),'percent':round(time.monotonic()-started)},config=runtime.config,root=runtime.root)
    thread=threading.Thread(target=worker,daemon=True);thread.start()
    try:yield
    finally:stopped.set();thread.join(timeout=.5)


def progress(percent: float | None = None,i: int | None = None,n: int | None = None,text: str | None = None) -> None:
    runtime=current()
    if not runtime:return
    fraction=max(0,min(1,(percent/100 if percent is not None else i/n if i is not None and n else 0)))
    try:
        db=database(runtime.config,runtime.root)
        try:
            with db:db.execute('UPDATE stage_runs SET progress=?,progress_text=? WHERE id=?',(fraction,text,runtime.run_id))
        finally:db.close()
    except Exception:return
    kinds={'ingest':'download_progress','transcribe':'transcribe_progress','visuals':'image_progress','voice':'voice_progress','render':'render_progress'}
    kind=kinds.get(runtime.stage,'progress');data={'percent':round(fraction*100,1),'i':i,'n':n}
    emit(runtime.job_id,kind,message=text,stage=runtime.stage,key='progress:'+str(runtime.stage),data=data)
