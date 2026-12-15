"""Final media checks and review material."""
from guideforge.core.stage import Stage, StageResult
from guideforge.core.registry import StageRegistry
from guideforge.core.context import JobContext
from guideforge.qc import run_checks

def register(registry: StageRegistry) -> None:
    @registry.register
    class QcStage(Stage):
        name='qc';order=10;version='1'
        reads=['render','voice','scene_plan'];uses_style=False;uses_llm=False
        config_keys=('audio','qc','video')
        def run(self, ctx: JobContext) -> StageResult:
            from guideforge.activity import emit
            emit(ctx.job_id,'qc_check',stage='qc',data={'what':'duration, audio, captions and picture safety'})
            return run_checks(ctx)
