"""Validate explicit approval targets and publish only the chosen current package."""
import json
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.errors import ApprovalRequired,GuideForgeError
from guideforge.db.repo import get_job,now,set_status


def validate_targets(targets: list[dict], config: Config) -> list[dict[str,str]]:
    modes={'youtube':{'export','api_private','api_public'},'facebook':{'export','api_draft','api_public'},'instagram':{'export','api_public'},'tiktok':{'export','api_draft'}}
    if not targets:raise ApprovalRequired('Choose at least one platform')
    seen=set();result=[]
    for target in targets:
        platform=target.get('platform');mode=target.get('mode')
        if platform not in config.platforms.enabled or platform in seen:raise ApprovalRequired('Choose each enabled platform at most once')
        if mode not in modes.get(platform,set()):raise ApprovalRequired(f'{platform} does not support {mode}')
        if mode=='api_public' and not config.publish.allow_public:raise ApprovalRequired('Public publishing is disabled; set publish.allow_public=true first')
        seen.add(platform);result.append({'platform':platform,'mode':mode})
    return result


def publish_job(job_id: str, targets: list[dict] | None = None, *, config: Config | None = None, root: Path | None = None, force: bool = False) -> str:
    from guideforge.core.jobs import approve_job
    from guideforge.core.pipeline import run_job
    approve_job(job_id,targets,config=config,root=root)
    return run_job(job_id,from_stage='publish',only_stage='publish',config=config,root=root,force_stages={'publish'},force_publish=force)
