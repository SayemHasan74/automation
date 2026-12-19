"""Pure scene-plan contract validation, enrichment and variety warnings."""
import math
import re
from copy import deepcopy
from itertools import groupby
from typing import Any
import jsonschema
from guideforge.config import Config
from guideforge.motion_vocab import build_scene_plan_schema
from guideforge.script_checks import word_count, normalized_words


def scene_payload(data: dict[str,Any]) -> dict[str,Any]:
    result=deepcopy(data)
    result.pop('fake',None)
    for scene in result.get('scenes',[]):
        if isinstance(scene.get('visual'),dict):scene['visual'].setdefault('map_reference_ids',[])
        for key in ('est_seconds','word_count','beat_texts'):
            scene.pop(key,None)
    return result


def check_scene_plan(data: dict[str,Any], script: dict[str,Any], config: Config, vocab: dict[str,list[str]], key_frame_ids: set[str], *, allow_reference_reuse: bool = False, allow_unmatched_empty_narration: bool = False) -> tuple[dict[str,Any],list[str],list[str]]:
    if not isinstance(data,dict):
        return {},['Scene plan must be a JSON object'],[]
    if not isinstance(script,dict) or not isinstance(script.get('beats'),list) or any(not isinstance(beat,dict) or not all(key in beat for key in ('id','kind','text')) for beat in script['beats']):
        return {},['Scene checks require valid script beats with id, kind and text'],[]
    result=scene_payload(data)
    cards={scene['id']:scene.pop('guide_card') for scene in result.get('scenes',[]) if isinstance(scene,dict) and 'id' in scene and 'guide_card' in scene}
    errors=list(jsonschema.Draft202012Validator(build_scene_plan_schema(vocab)).iter_errors(result))
    from guideforge.car_guide import card_schema
    for card in cards.values():errors.extend(jsonschema.Draft202012Validator(card_schema()).iter_errors(card))
    if errors:
        return result,['Scene schema: '+error.message for error in errors],[]
    for scene in result['scenes']:
        if scene['id'] in cards:scene['guide_card']=cards[scene['id']]
    problems: list[str]=[]
    warnings: list[str]=[]
    scenes=result['scenes']
    cfg=config.scene_plan
    minimum=min(cfg.min_scenes,len(script['beats']))
    if not minimum<=len(scenes)<=cfg.max_scenes:
        problems.append(f'Need {minimum} to {cfg.max_scenes} scenes; got {len(scenes)}')
    expected=[beat['id'] for beat in script['beats']]
    actual=[identity for scene in scenes for identity in scene['beat_ids']]
    if actual!=expected or any(not scene['beat_ids'] for scene in scenes):
        problems.append('Scenes must cover every beat exactly once, in order, with consecutive nonempty beat groups')
    hook=next((beat for beat in script['beats'] if beat['kind']=='hook'),None)
    if not scenes or hook is None or hook['id'] not in scenes[0]['beat_ids']:
        problems.append('First scene must contain the hook beat')
    scene_ids=[scene['id'] for scene in scenes]
    if len(set(scene_ids))!=len(scene_ids) or any(not identity.strip() for identity in scene_ids):
        problems.append('Scene ids must be nonempty and unique')
    lookup={beat['id']:beat for beat in script['beats']}
    used_frames: set[str]=set()
    for index,scene in enumerate(scenes):
        label=scene['id']
        beats=[lookup[identity] for identity in scene['beat_ids'] if identity in lookup]
        text=' '.join(beat['text'] for beat in beats)
        count=word_count(text)
        seconds=count/config.script.words_per_second
        scene.update(word_count=count,est_seconds=seconds,beat_texts=[beat['text'] for beat in beats])
        minimum_sec=min(cfg.min_scene_sec,seconds) if script.get('mode')=='owner_script' and len(script['beats'])<=2 and seconds>0 else cfg.min_scene_sec
        if not minimum_sec<=seconds<=cfg.max_scene_sec:
            problems.append(f'Scene {label} lasts {seconds:.2f}s; need {cfg.min_scene_sec} to {cfg.max_scene_sec}s; beats cannot be split')
        visual=scene['visual']
        prompt=visual['image_prompt'].casefold()
        if len(prompt.split())<12 or not any(word in prompt for word in ('day','night','morning','evening','sunset','sunrise','light','lit','shadow','camera','angle','view','overhead','top-down')):
            warnings.append(f'Scene {label}: image prompt needs a concrete setting, time/light and camera angle')
        identity=visual['key_frame_id']
        if visual['source']=='key_frame_restyle':
            if identity not in key_frame_ids:
                problems.append(f'Scene {label} needs an extracted key frame id')
            if identity in used_frames and not allow_reference_reuse:
                problems.append(f'Key frame {identity} is used more than once')
            used_frames.add(identity)
        elif identity:
            problems.append(f'Scene {label} must leave key_frame_id empty for this visual source')
        prompt=visual['image_prompt']
        if word_count(prompt)<8:
            problems.append(f'Scene {label} image prompt needs at least eight words')
        for term in cfg.banned_prompt_terms:
            if term.lower() in prompt.lower():
                problems.append(f'Scene {label} image prompt contains banned term: {term}')
        if any(mark in prompt for mark in ('"',"'",'“','”','‘','’')):
            problems.append(f'Scene {label} image prompt contains quotation marks')
        if re.search(r'\b(text|lettering|caption|inscription|signage|typography|slogan)\b',prompt,re.I):
            problems.append(f'Scene {label} image prompt must not request text inside the image')
        intensity=scene['camera']['intensity']
        if not math.isfinite(intensity):
            problems.append(f'Scene {label} camera intensity must be finite')
        elif not 0<=intensity<=1:
            scene['camera']['intensity']=min(1,max(0,intensity))
            warnings.append(f'Clipped camera intensity for {label} to the range 0..1')
        items=scene['text_stack']
        if len(items)>cfg.max_text_items:
            problems.append(f'Scene {label} has more than {cfg.max_text_items} text items')
        layers=[item['depth_layer'] for item in items]
        if any(not 0<=layer<=3 for layer in layers) or len(layers)!=len(set(layers)):
            problems.append(f'Scene {label} needs unique integer depth layers in 0..3')
        if scene['layout'] in {'text_only','image_with_text_stack'} and not items:
            problems.append(f'Scene {label} layout requires text items')
        if sum(item['emphasis'] for item in items)>1:
            problems.append(f'Scene {label} may emphasize only one text item')
        narration=set(normalized_words(text))
        for item in items:
            words=normalized_words(item['text'])
            if allow_unmatched_empty_narration and not narration:
                warnings.append(f'Scene {label} has no spoken words to match its label; review the on-screen text')
                continue
            if not words or len(words)>cfg.max_text_words:
                problems.append(f'Scene {label} text item needs one to {cfg.max_text_words} words')
            if not set(words)<=narration or re.search(r'[.!?](?:\s|$)',item['text']):
                problems.append(f'Scene {label} text items must be short narration keywords or numbers, not sentences')
        if index==0 and hook is not None and not (allow_unmatched_empty_narration and not normalized_words(hook['text'])):
            hook_words=set(normalized_words(hook['text']))
            if not any(item['role']=='headline' and normalized_words(item['text']) and set(normalized_words(item['text']))<=hook_words for item in items):
                problems.append('First scene needs a headline made from the hook words')
    moves=[scene['camera']['move'] for scene in scenes]
    if any(sum(1 for _ in group)>2 for _,group in groupby(moves)):
        warnings.append('More than two consecutive scenes use the same camera move')
    if any(sum(1 for _ in group)>3 for _,group in groupby(scene['transition_out'] for scene in scenes)):
        warnings.append('The same transition is used more than three times in a row')
    if len(set(moves))<3:
        warnings.append('Fewer than three distinct camera moves are used')
    return result,problems,warnings
