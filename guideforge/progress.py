"""Stage run accounting, historical medians and weighted progress."""
import json
import statistics
from datetime import datetime,timezone,timedelta
from pathlib import Path
from typing import Any
from guideforge.activity import current,emit,database
from guideforge.config import Config
from guideforge.db.repo import now
from guideforge.humanize import duration


def start(job: str,stage: str,version: int | None) -> int | None:
    runtime=current()
    if not runtime:return None
    runtime.stage=stage
    try:
        db=database(runtime.config,runtime.root)
        try:
            with db:cursor=db.execute('INSERT INTO stage_runs(job_id,stage,version,status,started_at) VALUES (?,?,?,?,?)',(job,stage,version,'running',now()))
            runtime.run_id=cursor.lastrowid
        finally:db.close()
    except Exception:runtime.run_id=None
    emit(job,'stage_started',stage=stage);return runtime.run_id


def finish(job: str,stage: str,status: str,seconds: float,version: int | None,warnings: list[str] | None = None,error: str | None = None) -> None:
    runtime=current()
    if not runtime:return
    try:
        db=database(runtime.config,runtime.root)
        try:
            with db:
                if status=='cached':
                    db.execute('INSERT INTO stage_runs(job_id,stage,version,status,started_at,finished_at,seconds,cache_hit,progress,warnings) VALUES (?,?,?,?,?,?,?,?,?,?)',(job,stage,version,status,now(),now(),0,1,1,len(warnings or [])))
                else:db.execute('UPDATE stage_runs SET status=?,finished_at=?,seconds=?,progress=?,warnings=?,error=? WHERE id=?',(status,now(),seconds,0 if status=='failed' else 1,len(warnings or []),error,runtime.run_id))
        finally:db.close()
    except Exception:pass
    kind={'done':'stage_finished','cached':'stage_cached','skipped':'stage_skipped','failed':'stage_failed'}[status]
    emit(job,kind,stage=stage,level='error' if error else 'success',data={'seconds':duration(seconds),'reason':error or next(iter(warnings or []),'not needed')})
    for warning in dict.fromkeys(warnings or []):emit(job,'warning',message=warning,stage=stage,level='warning')


def table(job: str,config: Config,root: Path) -> dict:
    from guideforge.core.registry import get_stages
    db=database(config,root)
    try:
        rows=[];total=sum(config.activity.stage_weights.values());completed=0;eta=0.;unknown=False
        for stage in get_stages():
            row=db.execute('SELECT * FROM stage_runs WHERE job_id=? AND stage=? ORDER BY id DESC LIMIT 1',(job,stage.name)).fetchone();item=dict(row) if row else {'stage':stage.name,'status':'pending','seconds':None,'progress':0,'version':None,'warnings':0,'cache_hit':0}
            history=[r[0] for r in db.execute("SELECT seconds FROM stage_runs WHERE stage=? AND status='done' AND seconds IS NOT NULL ORDER BY id DESC LIMIT 10",(stage.name,))]
            estimate=statistics.median(history) if history else None;done=item['status'] in {'done','cached','skipped'};fraction=1 if done else max(0,min(1,item.get('progress') or 0));completed+=config.activity.stage_weights.get(stage.name,0)*fraction
            remaining=0 if done else estimate*(1-fraction) if estimate is not None else None;item['eta_seconds']=remaining;rows.append(item)
            if config.activity.stage_weights.get(stage.name,0):
                if remaining is None:unknown=True
                else:eta+=remaining
        return {'pipeline':rows,'overall_percent':round(100*completed/total,1) if total else 100,'eta_seconds':None if unknown else round(eta,1)}
    finally:db.close()


def backfill(job: str,config: Config,root: Path) -> None:
    from guideforge.paths import ensure_data
    db=database(config,root)
    try:
        with db:
            for row in db.execute('SELECT * FROM job_stages WHERE job_id=? ORDER BY stage,version DESC',(job,)).fetchall():
                if db.execute('SELECT 1 FROM stage_runs WHERE job_id=? AND stage=?',(job,row['stage'])).fetchone():continue
                seconds=None
                if row['started_at'] and row['finished_at']:seconds=max(0,(datetime.fromisoformat(row['finished_at'])-datetime.fromisoformat(row['started_at'])).total_seconds())
                status=row['status'] if row['status'] in {'running','done','skipped','failed'} else 'failed'
                db.execute('INSERT INTO stage_runs(job_id,stage,version,status,started_at,finished_at,seconds,progress,error) VALUES (?,?,?,?,?,?,?,?,?)',(job,row['stage'],row['version'],status,row['started_at'],row['finished_at'],seconds,1 if status in {'done','skipped'} else 0,row['error']))
    finally:db.close()


def interrupted(config: Config,root: Path) -> None:
    db=database(config,root)
    try:
        jobs=[r[0] for r in db.execute("SELECT DISTINCT job_id FROM stage_runs WHERE status='running'")]
        with db:db.execute("UPDATE stage_runs SET status='failed',error='interrupted',finished_at=? WHERE status='running'",(now(),))
    finally:db.close()
    for job in jobs:emit(job,'app_restarted',config=config,root=root)
