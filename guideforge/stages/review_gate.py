from guideforge.core.stage import Stage, StageResult
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.stages._fake import fake_stage


def register(registry: StageRegistry) -> None:
    @registry.register
    class ReviewGateStage(Stage):
        name = 'review_gate'
        order = 12
        version = "1"
        reads = ['packaging']
        uses_style = False
        uses_llm = False
        config_keys = ('review',)

        def run(self, ctx: JobContext) -> StageResult:
            return fake_stage(self.name,ctx)
