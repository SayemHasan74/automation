"""Offline owner scene formatting uses the same vocabulary-backed fixture writer."""
from typing import Any
from guideforge.part4_fake import fake_scene_plan
from guideforge.script_checks import normalized_words


def owner_fake_plan(script: dict[str,Any]) -> dict[str,Any]:
    plans=[]
    for index,beat in enumerate(script['beats']):
        scene=fake_scene_plan({'beats':[beat]})['scenes'][0]
        scene['id']=f'owner_scene_{index+1}'
        scene['text_stack'][0]['text']=' '.join(normalized_words(beat['text'])[:2])
        scene['text_stack'][0]['role']='headline' if index==0 else 'keyword'
        scene['camera']['move']=('push_in','pull_out','orbit')[index%3]
        plans.append(scene)
    return {'music_mood':'none','scenes':plans}
