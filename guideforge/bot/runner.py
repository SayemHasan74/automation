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
        try:row=db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created_at,id LIMIT 1").fetchone()
        finally:db.close()
        if row is None:return False
        job=row['id'];self.current=job;message=self.messenger.ask_buttons('Queued: '+job,[[('Cancel','cancel:'+job)]]);last=0.0
        def progress(order: int,name: str) -> None:
            nonlocal last
            self.step=name
            if time.monotonic()-last>=4:
                try:self.messenger.edit_text(message,f'Step {order} of 13: {name}',[[('Cancel','cancel:'+job)]])
                except Exception:pass
                last=time.monotonic()
        try:
            with keep_awake():status=self.execute(job,config=self.config,root=self.root,progress=progress)
            if status=='awaiting_review':self.review(job)
        except Exception:
            self.messenger.ask_buttons('The job stopped. Retry continues from the last finished step.',[[('Retry','retry:'+job),('Details','details:'+job)]])
        finally:self.current=None;self.step=''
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
