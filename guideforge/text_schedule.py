"""Pure frame scheduling for scene text matched against the spoken words."""
import re
from typing import Any


def normalize(value: str) -> str:
    return ''.join(char for char in value.lower() if char.isalnum())


def text_defaults() -> dict[str,Any]:
    return {'depth':0.25,'bevel':0.02,'shadow_strength':0.5,'stack_overlap':0.55,'sizes':{'headline':0.30,'keyword':0.22,'number':0.34,'subtitle':0.14},'enter_frames':14,'exit_frames':10,'side_darken':0.45}


def caption_defaults() -> dict[str,Any]:
    return {'mode':'word_by_word','style':'pop3d','position':'lower_third','max_words_on_screen':4,'highlight_current_word':True,'font':'heading'}


def schedule_text_items(scene: dict[str,Any],words: list[dict[str,Any]],fps: int,enter_frames: int,exit_frames: int) -> list[dict[str,Any]]:
    result=[];start=scene['start_f'];end=scene['end_f'];scene_words=[word for word in words if word.get('scene_id',scene['id'])==scene['id']]
    for index,item in enumerate(scene['text_stack']):
        tokens=[normalize(token) for token in item['text'].split() if normalize(token)]
        matched=None
        if tokens:
            for n,word in enumerate(scene_words):
                if normalize(word['word'])!=tokens[0]:continue
                following=scene_words[n:n+len(tokens)]
                matches=sum(normalize(word['word'])==token for word,token in zip(following,tokens))
                if matches*2>=len(tokens):matched=word['start_f']-3;break
        appear=max(start+2,matched) if matched is not None else start+2+8*index
        if start==0 and item['role']=='headline':appear=start+2
        latest=end-(enter_frames+6)
        appear=min(appear,latest) if latest>=start+2 else start+2
        exit_start=end-exit_frames
        if exit_start<appear+enter_frames+6:exit_start=end
        result.append({**item,'appear_f':appear,'exit_start_f':exit_start})
    return result
