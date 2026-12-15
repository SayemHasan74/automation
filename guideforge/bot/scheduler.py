"""Local-time daily queueing and once-per-day maintenance inside the bot."""
import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
from guideforge.config import Config,get_config
from guideforge.core.jobs import create_job
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import now,transaction
from guideforge.discovery import discover
from guideforge.operations import backup
from guideforge.paths import ensure_data,repo_root
from guideforge.settings import set_local
from guideforge.errors import GuideForgeError


def due(config: Config,instant: datetime, *, already: bool = False) -> bool:
    local=instant.astimezone(ZoneInfo(config.app.timezone));hour,minute=map(int,config.schedule.time.split(':'));scheduled=local.replace(hour=hour,minute=minute,second=0,microsecond=0);elapsed=(local-scheduled).total_seconds()
    return bool(config.schedule.enabled and not already and local.weekday() in config.schedule.weekdays and 0<=elapsed<=max(30,config.schedule.catchup_hours*3600))


def schedule_setting(action: str,value: str = '', *, root: Path | None = None) -> None:
    if action=='time':
        try:datetime.strptime(value,'%H:%M')
        except ValueError:raise GuideForgeError('Use a time such as 19:00') from None
        update={'time':value}
    elif action in {'on','off'}:update={'enabled':action=='on'}
    else:raise GuideForgeError('Use schedule on, off or time HH:MM')
    set_local({'schedule':update},root=root)


def daily_run(config: Config | None = None,root: Path | None = None, *, messenger: Any = None,instant: datetime | None = None) -> dict:
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root);db=connect(data/'guideforge.db');migrate(db);day=(instant or datetime.now(ZoneInfo(config.app.timezone))).astimezone(ZoneInfo(config.app.timezone)).date().isoformat()
    try:
        with transaction(db):
            if db.execute('SELECT 1 FROM schedule_runs WHERE day=?',(day,)).fetchone():return {'found':0,'jobs':[],'note':'Daily run already recorded for today'}
            db.execute('INSERT INTO schedule_runs(day,started_at,found,made,note) VALUES (?,?,0,0,?)',(day,now(),'started'))
        from guideforge.activity import emit
        emit(None,'daily_run',config=config,root=root)
        candidates=discover(config=config,root=root) if config.discovery.enabled else [];used=db.execute("SELECT count FROM usage WHERE day=? AND kind='video'",(day,)).fetchone();remaining=max(0,config.limits.max_videos_per_day-(used[0] if used else 0));jobs=[];titles=[]
        for candidate in candidates[:min(config.schedule.videos_per_run,remaining)]:
            jobs.append(create_job(candidate.url,config=config,root=root,notes=candidate.meta.get('reason',''),source_style=candidate.meta.get('source_style'),source_summary=candidate.title));titles.append(candidate.title+' ['+json.loads((data/'jobs'/jobs[-1]/'job.json').read_text(encoding='utf-8'))['style_choice']['name']+': '+json.loads((data/'jobs'/jobs[-1]/'job.json').read_text(encoding='utf-8'))['style_choice']['reason']+']')
        note='Daily run: found '+str(len(candidates))+', '+('making '+', '.join(titles) if jobs else 'nothing queued')
        with db:db.execute('UPDATE schedule_runs SET found=?,made=?,note=? WHERE day=?',(len(candidates),len(jobs),note,day))
        emit(None,'daily_empty' if not jobs else 'daily_run_finished',message=note,config=config,root=root)
        if messenger:messenger.send_text(note)
        return {'found':len(candidates),'jobs':jobs,'note':note}
    except Exception:
        from guideforge.activity import emit
        emit(None,'daily_run_failed',level='error',message='The daily run failed. Open Health for help.',config=config,root=root)
        with db:db.execute('UPDATE schedule_runs SET note=? WHERE day=?',('Daily run failed; inspect logs before trying again',day))
        raise
    finally:db.close()


class Scheduler:
    def __init__(self,config: Config,root: Path,messenger: Any) -> None:self.config=config;self.root=root;self.messenger=messenger
    def tick(self,instant: datetime | None = None) -> None:
        instant=instant or datetime.now(ZoneInfo(self.config.app.timezone));data=ensure_data(self.config,self.root);db=connect(data/'guideforge.db');migrate(db);local=instant.astimezone(ZoneInfo(self.config.app.timezone));day=local.date().isoformat()
        try:
            already=bool(db.execute('SELECT 1 FROM schedule_runs WHERE day=?',(day,)).fetchone())
            if due(self.config,instant,already=already):
                if local.strftime('%H:%M')!=self.config.schedule.time:self.messenger.send_text('Starting the daily run as a catch-up.')
                daily_run(self.config,self.root,messenger=self.messenger,instant=instant)
            if local.hour>=3 and not db.execute('SELECT 1 FROM kv WHERE key=?',(f'backup:{day}',)).fetchone():
                backup(self.config,self.root)
                from guideforge.topics import sync_my_channels
                sync_my_channels(config=self.config,root=self.root)
                with db:db.execute('INSERT OR REPLACE INTO kv(key,value) VALUES (?,?)',(f'backup:{day}','done'))
        finally:db.close()
