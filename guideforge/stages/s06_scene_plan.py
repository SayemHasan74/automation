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


def repair_scene_labels(plan: dict, script: dict, max_words: int) -> list[str]:
    """Keep labels short and grounded in the narration for their own scene."""
    from guideforge.script_checks import normalized_words
    beats={beat['id']:beat['text'] for beat in script.get('beats',[])}
    hook=next((beat for beat in script.get('beats',[]) if beat.get('kind')=='hook'),None)
    warnings=[]
    for scene in plan.get('scenes',[]):
        spoken=' '.join(beats.get(identity,'') for identity in scene.get('beat_ids',[]))
        words=normalized_words(spoken)
        if not words:
            if scene.get('text_stack'):warnings.append('Could not derive on-screen text for scene '+str(scene.get('id',''))+'; review its labels.')
            continue
        for item in scene.get('text_stack',[]):
            current=normalized_words(item.get('text',''))
            if not current or len(current)>max_words or not set(current)<=set(words) or any(c in item['text'] for c in '.!?'):
                matching=[word for word in current if word in words][:max_words]
                item['text']=' '.join(matching or words[:max_words])
                warnings.append('Adjusted on-screen text for scene '+str(scene.get('id',''))+' to match its narration.')
        if hook and hook['id'] in scene.get('beat_ids',[]):
            hook_words=normalized_words(hook['text'])
            headlines=[item for item in scene.get('text_stack',[]) if item.get('role')=='headline']
            if hook_words and headlines and not any(set(normalized_words(item['text']))<=set(hook_words) and normalized_words(item['text']) for item in headlines):
                headlines[0]['text']=' '.join(hook_words[:max_words])
                warnings.append('Adjusted the opening label to match the opening narration.')
    return warnings


def register(registry: StageRegistry) -> None:
    @registry.register
    class ScenePlanStage(Stage):
        name='scene_plan'
        order=6
        version='6'
        reads=['understand','script']
        uses_style=True
        uses_llm=True
        config_keys=('llm','scene_plan','script.words_per_second')

        def run(self, ctx: JobContext) -> StageResult:
            script=stage_json(ctx,'script','json')
            understanding=stage_json(ctx,'understand','json')
            frames=extracted_frames(understanding,ctx.stage_dir('understand'),ctx.previous('understand'))
            from guideforge.car_guide import policy,enforce_plan,map_frames
            guide=policy(ctx.style)
            if guide:
                # Keep all source map references available for distinct destinations.
                map_frames(frames,ctx.stage_dir('understand'),guide)
            vocab=load_vocab(ctx.root)
            fake=ctx.config.llm.provider=='fake'
            cfg=validation_config(ctx.config,fake)
            label_warnings: list[str]=[]
            def validate(data: dict) -> list[str]:
                try:label_warnings[:]=repair_scene_labels(data,script,cfg.scene_plan.max_text_words)
                except (KeyError,TypeError,AttributeError):pass
                if guide:
                    try:
                        data=enforce_plan(data,frames,guide)
                        from guideforge.car_guide import repair_vehicle_coverage
                        data=repair_vehicle_coverage(data,frames,understanding,script)
                    except (ValidationFailure,KeyError,TypeError) as exc:return [str(exc)]
                problems=check_scene_plan(data,script,cfg,vocab,{frame['id'] for frame in frames},allow_reference_reuse=bool(guide),allow_unmatched_empty_narration=True)[1]
                if guide and not problems:
                    from guideforge.car_guide import vehicle_coverage_problems
                    problems.extend(vehicle_coverage_problems(data,frames,understanding))
                return problems
            if fake:
                if script.get('mode')=='owner_script':
                    from guideforge.owner_scene import owner_fake_plan
                    raw=owner_fake_plan(script)
                else:
                    raw=fake_scene_plan(script)
                if (ctx.job_dir/'redo/scene_plan.txt').is_file():
                    raw['scenes'][0]['text_stack'][0]['text']='Route' if 'route' in script['beats'][0]['text'].lower() else script['beats'][0]['text'].split()[0].strip('.,!?')
                    raw['scenes'][0]['camera']['move']='pull_out'
                if guide:
                    for index,scene in enumerate(raw['scenes']):scene['visual'].update(source='key_frame_restyle',key_frame_id=frames[index%len(frames)]['id'])
                    if guide.get('opening_prefix'):raw['scenes'][0]['text_stack'][0]['text']=' '.join(script['beats'][0]['text'].split()[-3:]).rstrip('.')
                problems=validate(raw)
                if problems: raise ValidationFailure(problems)
            else:
                notes,feedback=owner_inputs(ctx.job_dir,self.name)
                visual=ctx.style['visual.json']
                style=visual['image_style']
                max_scenes=min(cfg.scene_plan.max_scenes,len(script['beats']))
                min_scenes=min(cfg.scene_plan.min_scenes,max_scenes)
                prompt=render_prompt('scene_plan',ctx,beats_json=json.dumps([{key:beat[key] for key in ('id','kind','text','emphasis_words')} for beat in script['beats']],ensure_ascii=False),key_frames_json=json.dumps(frames,ensure_ascii=False),vocab_json=json.dumps(vocab),visual_json=json.dumps(visual,ensure_ascii=False),image_style_look=style['look'],image_style_avoid=style['avoid'],owner_script_present='yes' if script.get('mode')=='owner_script' else 'no',min_scenes=min_scenes,max_scenes=max_scenes,max_scene_sec=cfg.scene_plan.max_scene_sec,max_text_items=cfg.scene_plan.max_text_items,max_text_words=cfg.scene_plan.max_text_words,owner_notes=notes,owner_feedback=feedback)
                if guide:
                    subject=stage_json(ctx,'understand','json')
                    prompt+='\nEach scene must contain one or more consecutive beats. Use each beat exactly once in order. There are '+str(len(script['beats']))+' beats, so use at most '+str(max_scenes)+' scenes. Group vehicles visible together in the same source frame.\nSelected vehicles and their source moment IDs: '+json.dumps(subject.get('vehicle_identities',[]),ensure_ascii=False)+'\nShow each selected vehicle and the relevant maps; use matching source moments.'
                if guide:prompt+='\nCAR GUIDE OVERRIDES (take priority over generic directing suggestions):\n'+guide['scene_instructions']
                raw=draft_with_repair(ctx,'scene_plan',prompt,build_scene_plan_schema(vocab),validate,repair_attempts=guide.get('scene_repair_attempts',1))
            if guide:
                raw=enforce_plan(raw,frames,guide)
                from guideforge.car_guide import repair_vehicle_coverage
                raw=repair_vehicle_coverage(raw,frames,understanding,script)
            enriched,problems,warnings=check_scene_plan(raw,script,cfg,vocab,{frame['id'] for frame in frames},allow_reference_reuse=bool(guide),allow_unmatched_empty_narration=True)
            warnings.extend(label_warnings)
            if problems: raise ValidationFailure(problems)
            if guide:
                from guideforge.car_guide import location_frames
                expected={f['id'] for f in location_frames(frames,guide)}
                shown={scene['visual']['key_frame_id'] for scene in enriched['scenes']}
                if expected-shown:warnings.append('Some preferred source location views were not selected; review the route visuals.')
                count=sum(f.get('kind')=='map' for f in frames)
                if count<guide['map_min_views']:warnings.append(f'Map coverage: using {count} available source views; {guide["map_min_views"]} is a preference, not a requirement. Missing views were not invented.')
            if guide.get('presentation',{}).get('template')=='stacked_editorial':
                from guideforge.car_guide import add_guide_cards
                warnings.extend(add_guide_cards(ctx,enriched,script,guide))
            return write_scene_plan(ctx.stage_dir(self.name),enriched,warnings,fake=fake)
