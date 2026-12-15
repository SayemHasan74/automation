"""Typed, JSON-friendly engine entry points for a future dashboard; no server."""
import json
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.paths import repo_root,ensure_data
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import get_job,list_jobs
from guideforge.errors import GuideForgeError
from guideforge.platform_utils import atomic_text


def create_job(source: str | None = None, *, overrides: dict[str,Any] | None = None,config: Config | None = None,root: Path | None = None,**options: Any) -> dict:
    from guideforge.core.jobs import create_job as create
    return {'job_id':create(source,overrides=overrides,config=config,root=root,**options)}


def jobs(*,config: Config | None = None,root: Path | None = None) -> list[dict]:
    with connect(ensure_data(config or get_config(),root)/'guideforge.db') as db:
        migrate(db);return [dict(row) for row in list_jobs(db)]


def show_job(job_id: str, *, config: Config | None = None,root: Path | None = None) -> dict:
    data=ensure_data(config or get_config(),root)
    with connect(data/'guideforge.db') as db:
        migrate(db);job=dict(get_job(db,job_id));job['stages']=[dict(row) for row in db.execute('SELECT * FROM job_stages WHERE job_id=? ORDER BY stage,version',(job_id,))]
    job['snapshot']=json.loads((data/'jobs'/job_id/'job.json').read_text(encoding='utf-8'));return job


def diff(job_id: str,stage: str,v1: int,v2: int, *, config: Config | None = None,root: Path | None = None) -> dict:
    from guideforge.changes import job_diff
    return job_diff(job_id,stage,v1,v2,config=config,root=root)


def redo(job_id: str,feedback: str, *, config: Config | None = None,root: Path | None = None) -> dict:
    from guideforge.redo import apply_feedback
    return apply_feedback(job_id,feedback,config=config,root=root)


def approve(job_id: str,targets: list[dict[str,str]] | None = None, *, config: Config | None = None,root: Path | None = None) -> dict:
    from guideforge.core.jobs import approve_job
    approve_job(job_id,targets,config=config,root=root);return {'job_id':job_id,'approved':True}


def edit_style_file(name: str,file: str,text: str, *, root: Path | None = None) -> dict:
    from guideforge.styles import profile_folder
    if file not in {'style_guide.md','visual.json','voice.json','topic.json','pronunciation.json','feedback_rules.md'}:raise GuideForgeError('Choose an editable profile file')
    folder=profile_folder((root or repo_root())/'style',name)
    if file.endswith('.json'):
        if not isinstance(json.loads(text),dict):raise GuideForgeError('Profile JSON must be an object')
    atomic_text(folder/file,text);return {'profile':name,'file':file,'saved':True}


def assets(*,root: Path | None = None) -> dict:
    from guideforge.assets import asset_files
    from guideforge.music import music_list
    return {**{kind:[path.name for path in asset_files(kind,root)] for kind in ('backgrounds','sfx')},'music':music_list(root)}


def schedule(*,config: Config | None = None) -> dict:
    return (config or get_config()).schedule.model_dump()


def new_style(name: str,source: str = 'default', *, root: Path | None = None) -> dict:
    from guideforge.styles import new_profile
    folder=new_profile(name,source,root=root);return {'name':folder.name,'path':str(folder)}


def set_schedule(action: str,value: str = '', *, root: Path | None = None) -> dict:
    from guideforge.bot.scheduler import schedule_setting
    schedule_setting(action,value,root=root);return {'saved':True,'action':action,'value':value}
