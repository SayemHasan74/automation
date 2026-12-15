"""One worker, durable oldest-first queue, cancellation and interrupted-run recovery."""
import threading
import time
from pathlib import Path
from typing import Any,Callable
from guideforge.config import Config
from guideforge.core.pipeline import run_job
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import set_status
from guideforge.paths import ensure_data
from guideforge.platform_utils import keep_awake

class JobRunner:
    def __init__(self,config: Config,root: Path,messenger: Any,review: Callable[[str],None], *, execute: Callable = run_job) -> None:
        self.config=config;self.root=root;self.messenger=messenger;self.review=review;self.execute=execute;self.paused=False;self.busy=False;self.current:str | None=None;self.step='';self._stop=threading.Event();self._thread:threading.Thread | None=None;self._actions:list[Callable[[],None]]=[];self._actions_lock=threading.Lock()
    def recover(self) -> None:
        db=connect(ensure_data(self.config,self.root)/'guideforge.db');migrate(db)
        try:
            for row in db.execute("SELECT id FROM jobs WHERE status IN ('running','publishing') ORDER BY created_at").fetchall():
                key='recovery:'+row['id'];saved=db.execute('SELECT value FROM kv WHERE key=?',(key,)).fetchone();count=int(saved[0]) if saved else 0
                if count: set_status(db,row['id'],'failed',error='Interrupted twice. Use Retry to resume manually.')
                else:
                    with db:db.execute('INSERT OR REPLACE INTO kv(key,value) VALUES (?,?)',(key,'1'))
                    set_status(db,row['id'],'queued')
        finally:db.close()
    def submit(self,action: Callable[[],None]) -> None:
        with self._actions_lock:self._actions.append(action)
    def retry(self,job: str) -> None:
        db=connect(ensure_data(self.config,self.root)/'guideforge.db')
        try:set_status(db,job,'queued')
        finally:db.close()
    def cancel(self,job: str | None = None) -> None:
        selected=job or self.current
        if selected:
            db=connect(ensure_data(self.config,self.root)/'guideforge.db')
            try:set_status(db,selected,'cancelled')
            finally:db.close()
    def run_once(self) -> bool:
        if self.paused:return False
        with self._actions_lock:action=self._actions.pop(0) if self._actions else None
        if action:
            self.busy=True
            try:
                with keep_awake():action()
            except Exception:self.messenger.send_text('That action failed. Check the job details and try again.')
            finally:self.busy=False
            return True
        db=connect(ensure_data(self.config,self.root)/'guideforge.db');migrate(db)
        try:row=db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY COALESCE((SELECT value FROM kv WHERE key='queue-front:'||jobs.id),created_at),id LIMIT 1").fetchone()
        finally:db.close()
        if row is None:return False
        job=row['id'];self.current=job;message=self.messenger.ask_buttons('Queued: '+job,[[('Cancel','cancel:'+job)]]);last=0.0
        def progress(order: int,name: str) -> None:
            nonlocal last
            self.step=name
            from guideforge.activity import latest
            human=latest(job,config=self.config,root=self.root)
            status_text=human[-1]['message'] if human else f'Step {order} of 13: {name}'
            if time.monotonic()-last>=4:
                try:self.messenger.edit_text(message,status_text,[[('Cancel','cancel:'+job)]])
                except Exception:pass
                last=time.monotonic()
        watcher_stop=threading.Event()
        def watch() -> None:
            while not watcher_stop.wait(4):
                from guideforge.activity import latest
                rows=latest(job,config=self.config,root=self.root)
                if rows:
                    try:self.messenger.edit_text(message,rows[-1]['message'],[[('Cancel','cancel:'+job)]])
                    except Exception:pass
        threading.Thread(target=watch,daemon=True).start()
        db=connect(ensure_data(self.config,self.root)/'guideforge.db')
        try:resume=db.execute('SELECT value FROM kv WHERE key=?',('resume:'+job,)).fetchone()
        finally:db.close()
        status=None
        try:
            with keep_awake():status=self.execute(job,config=self.config,root=self.root,progress=progress,**({'from_stage':resume[0]} if resume else {}))
            if status=='awaiting_review':self.review(job)
        except Exception:
            self.messenger.ask_buttons('The job stopped. Retry continues from the last finished step.',[[('Retry','retry:'+job),('Details','details:'+job)]])
        finally:
            watcher_stop.set();self.current=None;self.step=''
            db=connect(ensure_data(self.config,self.root)/'guideforge.db')
            with db:
                if status!='queued':db.execute('DELETE FROM kv WHERE key=?',('resume:'+job,))
                db.execute('DELETE FROM kv WHERE key=?',('queue-front:'+job,))
            db.close()
        return True
    def start(self) -> None:
        self.recover()
        def worker() -> None:
            while not self._stop.is_set():
                try:worked=self.run_once()
                except Exception:worked=False
                if not worked:self._stop.wait(1)
        self._thread=threading.Thread(target=worker,name='GuideForge-job-runner',daemon=True);self._thread.start()
    def stop(self) -> None:self._stop.set()
