"""Stage 06: validated image/motion/text contract for Parts 5-9."""
import json
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.errors import ValidationFailure
from guideforge.motion_vocab import load_vocab, build_scene_plan_schema
from guideforge.part4_artifacts import stage_json, owner_inputs, extracted_frames, draft_with_repair, write_scene_plan
from guideforge.part4_fake import fake_scene_plan
from guideforge.prompts import render_prompt
from guideforge.scene_checks import check_scene_plan
from guideforge.script_checks import validation_config


def register(registry: StageRegistry) -> None:
    @registry.register
    class ScenePlanStage(Stage):
        name='scene_plan'
        order=6
        version='1'
        reads=['understand','script']
        uses_style=True
        uses_llm=True
        config_keys=('llm','scene_plan','script.words_per_second')

        def run(self, ctx: JobContext) -> StageResult:
            script=stage_json(ctx,'script','json')
            understanding=stage_json(ctx,'understand','json')
            frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'))
            vocab=load_vocab(ctx.root)
            fake=ctx.config.llm.provider=='fake'
            cfg=validation_config(ctx.config,fake)
            def validate(data: dict) -> list[str]:
                return check_scene_plan(data,script,cfg,vocab,{frame['id'] for frame in frames})[1]
            if fake:
                if script.get('mode')=='owner_script':
                    from guideforge.owner_scene import owner_fake_plan
                    raw=owner_fake_plan(script)
                else:
                    raw=fake_scene_plan(script)
                problems=validate(raw)
                if problems: raise ValidationFailure(problems)
            else:
                notes,feedback=owner_inputs(ctx.job_dir,self.name)
                visual=ctx.style['visual.json']
                style=visual['image_style']
                prompt=render_prompt('scene_plan',ctx,beats_json=json.dumps([{key:beat[key] for key in ('id','kind','text','emphasis_words')} for beat in script['beats']],ensure_ascii=False),key_frames_json=json.dumps(frames,ensure_ascii=False),vocab_json=json.dumps(vocab),visual_json=json.dumps(visual,ensure_ascii=False),image_style_look=style['look'],image_style_avoid=style['avoid'],owner_script_present='yes' if script.get('mode')=='owner_script' else 'no',min_scenes=min(cfg.scene_plan.min_scenes,len(script['beats'])) if script.get('mode')=='owner_script' else cfg.scene_plan.min_scenes,max_scenes=cfg.scene_plan.max_scenes,max_scene_sec=cfg.scene_plan.max_scene_sec,max_text_items=cfg.scene_plan.max_text_items,max_text_words=cfg.scene_plan.max_text_words,owner_notes=notes,owner_feedback=feedback)
                raw=draft_with_repair(ctx,'scene_plan',prompt,build_scene_plan_schema(vocab),validate)
            enriched,problems,warnings=check_scene_plan(raw,script,cfg,vocab,{frame['id'] for frame in frames})
            if problems: raise ValidationFailure(problems)
            return write_scene_plan(ctx.stage_dir(self.name),enriched,warnings,fake=fake)
