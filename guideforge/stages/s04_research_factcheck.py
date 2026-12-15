"""Stage 04: verify source claims, filter usable facts, stop unsafe work."""
import json
from guideforge.claim_checks import select_claims, filter_claims, cancellation_reason
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.db.repo import set_status
from guideforge.part4_artifacts import stage_json, write_factcheck
from guideforge.part4_fake import fake_claims
from guideforge.prompts import render_prompt, wrap_untrusted
from guideforge.schemas import load_schema


def register(registry: StageRegistry) -> None:
    @registry.register
    class FactcheckStage(Stage):
        name='research_factcheck'
        order=4
        version='2'
        reads=['understand']
        uses_style=False
        uses_llm=True
        config_keys=('llm','factcheck','style.active')

        def run(self, ctx: JobContext) -> StageResult:
            understanding=stage_json(ctx,'understand','json')
            fake=ctx.config.llm.provider=='fake'
            claims=select_claims(fake_claims() if fake else understanding['claims'],ctx.config.factcheck.max_claims)
            blocked=cancellation_reason(understanding,ctx.config.factcheck.min_usable_claims,ctx.config)
            if fake or not ctx.config.factcheck.enabled or blocked:
                raw={'could_search':False,'checked':[{'claim_id':claim['id'],'verdict':'unverifiable','note':'Offline fixture; not independently verified' if fake else 'Verification disabled or blocked','source_urls':[]} for claim in claims],'extra_context':[]}
            else:
                prompt=render_prompt('factcheck',ctx,game_context=understanding['game_context'],topic=understanding['topic'],claims_json=wrap_untrusted('claims',json.dumps(claims,ensure_ascii=False)))
                raw=ctx.complete('factcheck',prompt,schema=load_schema('factcheck'),search=ctx.config.factcheck.use_search).json
                if raw is None:
                    from guideforge.errors import ValidationFailure
                    raise ValidationFailure(['Fact checking requires a JSON object'])
            import jsonschema
            jsonschema.validate(raw,load_schema('factcheck'))
            usable,dropped,warnings=filter_claims(claims,raw,ctx.config)
            result=write_factcheck(ctx.stage_dir(self.name),raw,claims,usable,dropped,warnings)
            from guideforge.inputs import owner_text
            reason=cancellation_reason(understanding,len(usable),ctx.config,owner_script_present=bool(owner_text(ctx.job_dir).strip()))
            if reason:
                set_status(ctx.db,ctx.job_id,'cancelled',self.name,reason)
            return result
