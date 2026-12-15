"""Open an existing job for plain Python editing services without executing stages."""
import json
from contextlib import contextmanager
from typing import Iterator, Any
from pathlib import Path
from guideforge.config import Config, get_config, get_platform_specs
from guideforge.core.context import JobContext
from guideforge.core.hashing import load_style
from guideforge.core.quota import Quota
from guideforge.core.registry import get_stages
from guideforge.core.pipeline import current_result
from guideforge.core.jobs import dry_config
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import get_job
from guideforge.paths import ensure_data,repo_root
from guideforge.logging_setup import setup_logging
from guideforge.providers.registry import registry

@contextmanager
def open_job(job_id: str, *, config: Config | None = None, root: Path | None = None) -> Iterator[JobContext]:
    root=root or repo_root();current=config or get_config();data=ensure_data(current,root)
    db=connect(data/'guideforge.db');migrate(db);logger=None
    try:
        job=get_job(db,job_id);cfg=Config.model_validate(json.loads(job['config_snapshot_json']))
        if 'images' not in json.loads(job['config_snapshot_json']):
            cfg.images=current.images.model_copy(deep=True)
            cfg.providers.image=current.providers.image if cfg.llm.provider!='fake' else cfg.providers.image
            cfg.providers.depth='fake' if cfg.providers.image=='fake' else current.providers.depth
        job_dir=data/'jobs'/job_id;logger=setup_logging(data,job_dir)
        style,_=load_style(root/'style',cfg.style.active)
        from guideforge.job_overrides import effective_style
        style=effective_style(style,job_dir)
        render_scale=1.0
        available = registry()
        providers: dict[str,Any] = {}
        for kind,name in {**cfg.providers.model_dump(),"llm":cfg.llm.provider}.items():
            kwargs: dict[str,Any] = {}
            if kind == 'download' and job['source_key'].startswith('file:') and name!='fake':
                name='localfile'
            if kind == 'tts':
                kwargs={'config':cfg}
            elif kind in {'image','depth'} and name!='fake':
                from guideforge.core.quota import Quota
                kwargs={'config':cfg,'root':root,'job_dir':job_dir,'quota':Quota(db,cfg),'logger':logger}
            elif kind == 'publish':
                kwargs = {"export_dir":data / "exports" / job_id}
            elif kind == 'llm' and name == 'codex_cli':
                from guideforge.core.quota import Quota
                kwargs = {"config":cfg,"root":root,"job_dir":job_dir,"quota":Quota(db,cfg)}
            elif (kind,name) in {('download','ytdlp'),('transcribe','faster_whisper')}:
                kwargs = {"config":cfg,"root":root,"logger":logger}
            elif (kind,name)==('download','localfile'):
                kwargs = {"config":cfg}
            providers[kind] = available.get_provider(kind,name,**kwargs)
        ctx = JobContext(job_id,job_dir,cfg,style,providers,db,logger,json.loads(job['model_override_json']),None,{})
        ctx.root = root
        ctx.render_scale = render_scale
        ctx.platform_specs = get_platform_specs(root)
        for stage in get_stages():
            found=current_result(db,job_id,stage,job_dir)
            if found:
                _,result,folder=found;ctx.results[stage.name]=result;ctx.directories[stage.name]=folder
        yield ctx
    finally:
        db.close()
        if logger:
            for handler in logger.handlers[:]:logger.removeHandler(handler);handler.close()
