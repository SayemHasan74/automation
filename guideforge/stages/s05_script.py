"""Stage 05: original spoken narration with one code-driven repair."""
import json
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.errors import ValidationFailure
from guideforge.part4_artifacts import stage_json, owner_inputs, prior_script, draft_with_repair, write_script
from guideforge.part4_fake import fake_script
from guideforge.prompts import render_prompt, wrap_untrusted
from guideforge.schemas import load_schema
from guideforge.script_checks import check_script, word_targets, validation_config


def register(registry: StageRegistry) -> None:
    @registry.register
    class ScriptStage(Stage):
        name='script'
        order=5
        version='1'
        reads=['understand','research_factcheck']
        uses_style=True
        uses_llm=True
        config_keys=('llm','script','video')

        def run(self, ctx: JobContext) -> StageResult:
            from guideforge.inputs import owner_text
            owner=owner_text(ctx.job_dir)
            understanding=stage_json(ctx,'understand','json')
            if owner.strip():
                from guideforge.owner_checks import check_owner_script,format_owner_fake
                notes,_=owner_inputs(ctx.job_dir,self.name)
                fake=ctx.config.llm.provider=='fake'
                def validate_owner(draft: dict) -> list[str]:
                    return check_owner_script(draft,owner,ctx.config)[0]
                if fake:
                    raw=format_owner_fake(owner,ctx.config.script.max_hook_words,max(1,int(ctx.config.scene_plan.max_scene_sec*ctx.config.script.words_per_second)))
                    problems=validate_owner(raw)
                    if problems: raise ValidationFailure(problems)
                else:
                    prompt=render_prompt('script_owner',ctx,topic=understanding.get('topic',''),game_context=understanding.get('game_context',''),owner_notes=notes,owner_script=owner)
                    _,feedback=owner_inputs(ctx.job_dir,self.name)
                    if feedback:prompt+='\nOwner feedback (keep owner wording and facts):\n'+wrap_untrusted('owner feedback',feedback)+'\nPrevious formatted script:\n'+prior_script(ctx)
                    raw=draft_with_repair(ctx,'script',prompt,load_schema('script'),validate_owner)
                _,warnings=check_owner_script(raw,owner,ctx.config)
                return write_script(ctx.stage_dir(self.name),raw,ctx.config.script.words_per_second,fake=fake,mode='owner_script',warnings=warnings)
            claims=stage_json(ctx,'research_factcheck','claims')
            fake=ctx.config.llm.provider=='fake'
            cfg=validation_config(ctx.config,fake)
            # Transcript and caption are only validator inputs, never prompt variables.
            meta=stage_json(ctx,'ingest','meta')
            transcript=stage_json(ctx,'transcribe','transcript')
            source=' '.join(segment['text'] for segment in transcript['segments'])
            def validate(data: dict) -> list[str]:
                return check_script(data,claims,source,meta.get('description') or '',cfg)
            if fake:
                raw=fake_script()
                problems=validate(raw)
                if problems: raise ValidationFailure(problems)
            else:
                notes,feedback=owner_inputs(ctx.job_dir,self.name)
                target,minimum,maximum=word_targets(cfg)
                prompt=render_prompt('script',ctx,topic=understanding['topic'],game_context=understanding['game_context'],claims_usable_json=wrap_untrusted('usable_claims',json.dumps(claims,ensure_ascii=False)),key_moments_summary=wrap_untrusted('moments','\n'.join(f"{moment['id']}: {moment['description']}" for moment in understanding['key_moments'])),target_words=target,min_words=minimum,max_words=maximum,min_tips=cfg.script.min_tips,max_tips=cfg.script.max_tips,max_hook_words=cfg.script.max_hook_words,owner_notes=notes,owner_feedback=feedback,previous_script=prior_script(ctx))
                raw=draft_with_repair(ctx,'script',prompt,load_schema('script'),validate)
            return write_script(ctx.stage_dir(self.name),raw,cfg.script.words_per_second,fake=fake)
