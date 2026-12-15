"""SQLite-safe backups, repository status and explicit updates."""
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from guideforge.config import Config,get_config
from guideforge.db.connection import connect,migrate
from guideforge.errors import GuideForgeError
from guideforge.paths import ensure_data,repo_root
from guideforge.platform_utils import update_command
from guideforge.subprocess_utils import run_command


def backup(config: Config | None = None,root: Path | None = None) -> Path:
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root);folder=data/'backups'/datetime.now(ZoneInfo(config.app.timezone)).strftime('%Y%m%d');folder.mkdir(parents=True,exist_ok=True)
    source=connect(data/'guideforge.db');migrate(source);destination=connect(folder/'guideforge.db')
    try:source.backup(destination)
    finally:destination.close();source.close()
    local=root/'config/local.json'
    if local.is_file():shutil.copyfile(local,folder/'local.json')
    for old in sorted((p for p in (data/'backups').iterdir() if p.is_dir() and p.name.isdigit() and len(p.name)==8),key=lambda p:p.name,reverse=True)[7:]:
        if old.is_dir() and old.name.isdigit():shutil.rmtree(old)
    from guideforge.activity import emit
    emit(None,'backup_done',config=config,root=root)
    return folder


def git_status(root: Path | None = None, *, fetch: bool = False) -> dict:
    root=root or repo_root();git=shutil.which('git')
    if not git:return {'available':False,'message':'Install git; run doctor for the command'}
    def run(*args: str) -> str:return run_command([git,*args],timeout=60,cwd=root).stdout.strip()
    try:
        commit=run('rev-parse','--short','HEAD');branch=run('branch','--show-current');remote=bool(run('remote'));dirty=bool(run('status','--porcelain'));ahead=0
        if fetch and remote:run('fetch')
        try:ahead=int(run('rev-list','--count','HEAD..@{upstream}'))
        except GuideForgeError:pass
        subjects=[]
        if ahead:
            try:subjects=run('log','--format=%s','-10','HEAD..@{upstream}').splitlines()
            except GuideForgeError:pass
        return {'available':True,'commit':commit,'branch':branch,'remote':remote,'dirty':dirty,'updates':ahead,'pending_commits':subjects}
    except GuideForgeError:return {'available':False,'message':'This folder is not a git repository with a commit'}


def update(config: Config | None = None,root: Path | None = None) -> str:
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root)
    from guideforge.locking import pipeline_lock
    with pipeline_lock(data):
        db=connect(data/'guideforge.db');migrate(db)
        try:
            if db.execute("SELECT 1 FROM jobs WHERE status IN ('running','publishing') LIMIT 1").fetchone():raise GuideForgeError('A job is running. Finish or cancel it before updating.')
        finally:db.close()
        status=git_status(root)
        if not status.get('available') or not status.get('remote'):raise GuideForgeError('Updates need a git checkout with a configured remote')
        if status.get('dirty'):raise GuideForgeError('Update stopped: local changes exist. Commit or resolve them first; nothing was stashed or reset.')
        result=run_command(update_command(root),timeout=3600,cwd=root)
        return 'Update completed.\n'+result.stdout[-6000:]
