"""Bounded, portable per-video owner inputs shared by CLI and future bot."""
import json
import shutil
from contextlib import closing
from pathlib import Path
from guideforge.config import Config,get_config
from guideforge.db.connection import connect
from guideforge.db.repo import get_job
from guideforge.errors import GuideForgeError
from guideforge.paths import ensure_data,sanitize_name
from guideforge.platform_utils import atomic_text


def normalize_newlines(text: str) -> str:
    return text.replace('\r\n','\n').replace('\r','\n')


def bounded_text(text: str, limit: int, label: str) -> str:
    text=normalize_newlines(text)
    if len(text)>limit: raise GuideForgeError(f'{label} exceeds {limit} characters')
    return text


def input_folder(job_id: str, config: Config | None = None, root: Path | None = None) -> Path:
    data=ensure_data(config or get_config(),root)
    with closing(connect(data/'guideforge.db')) as db: get_job(db,job_id)
    return data/'jobs'/job_id


def add_notes(job_id: str, text: str, *, append: bool = False, config: Config | None = None, root: Path | None = None) -> Path:
    folder=input_folder(job_id,config,root)
    path=folder/'notes.txt'
    if append and path.exists(): text=path.read_text(encoding='utf-8').rstrip('\n')+'\n'+text
    atomic_text(path,bounded_text(text,4000,'Owner notes'))
    return path


def set_owner_script(job_id: str, file: Path | str, *, config: Config | None = None, root: Path | None = None) -> Path:
    folder=input_folder(job_id,config,root)
    text=bounded_text(Path(file).read_text(encoding='utf-8'),6000,'Owner script')
    path=folder/'owner_script.txt'
    atomic_text(path,text)
    if text.strip():
        with closing(connect(folder.parent.parent/'guideforge.db')) as db:
            job=get_job(db,job_id)
            if job['status']=='cancelled' and (job['error'] or '').startswith('Not enough verified tips ('):
                from guideforge.db.repo import set_status
                set_status(db,job_id,'queued')
    return path


def add_owner_file(job_id: str, file: Path | str, *, config: Config | None = None, root: Path | None = None) -> Path:
    folder=input_folder(job_id,config,root)
    source=Path(file)
    if not source.is_file(): raise GuideForgeError('Owner reference file does not exist')
    if source.stat().st_size>2*1024*1024: raise GuideForgeError('Owner reference exceeds 2 MB')
    dest=folder/'owner_files'/sanitize_name(source.name)
    existing=list(dest.parent.iterdir()) if dest.parent.exists() else []
    if not dest.exists() and len(existing)>=10: raise GuideForgeError('At most 10 owner reference files are allowed')
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,dest)
    job=folder/'job.json';data=json.loads(job.read_text(encoding='utf-8'))
    data['owner_files']=sorted(p.relative_to(folder).as_posix() for p in dest.parent.iterdir() if p.is_file())
    atomic_text(job,json.dumps(data,indent=2,ensure_ascii=False))
    return dest


def owner_text(job_dir: Path) -> str:
    path=job_dir/'owner_script.txt'
    return path.read_text(encoding='utf-8') if path.is_file() else ''
