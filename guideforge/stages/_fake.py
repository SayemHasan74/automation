"""The retained foundation review gate; work stages have concrete implementations."""
from guideforge.core.context import JobContext
from guideforge.core.stage import StageResult
from guideforge.db.repo import set_status


def fake_stage(name: str,ctx: JobContext) -> StageResult:
    if name!='review_gate':raise ValueError('Only review_gate uses the foundation helper')
    set_status(ctx.db,ctx.job_id,'awaiting_review','review_gate')
    return StageResult(data={'waiting':True})
