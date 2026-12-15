"""Validate new narration against scenes the owner explicitly chose to retain."""
from typing import Any
from guideforge.core.context import JobContext


def retained_plan(ctx: JobContext) -> dict[str,Any] | None:
    pin=ctx.db.execute('SELECT 1 FROM kv WHERE key=?',(f'pin:{ctx.job_id}:scene_plan',)).fetchone()
    if not pin:return None
    from guideforge.core.pipeline import current_result
    from guideforge.core.registry import get_stages
    from guideforge.part4_artifacts import read_json
    stage=next(s for s in get_stages() if s.name=='scene_plan')
    found=current_result(ctx.db,ctx.job_id,stage,ctx.job_dir)
    return read_json(found[2]/found[1].files['json']) if found else None


def compatibility_problems(script: dict,plan: dict,ctx: JobContext) -> list[str]:
    from guideforge.scene_checks import check_scene_plan
    from guideforge.script_checks import validation_config
    from guideforge.motion_vocab import load_vocab
    from guideforge.part4_artifacts import stage_json,extracted_frames
    understanding=stage_json(ctx,'understand','json')
    frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'))
    return check_scene_plan(plan,script,validation_config(ctx.config),load_vocab(ctx.root),{f['id'] for f in frames},allow_reference_reuse=True)[1]
