"""Deterministic feedback routing, cross-checking model suggestions without hiding guesses."""
import re
from typing import Any


def route_feedback(text: str, classified: list[dict] | None = None) -> dict[str,Any]:
    lower=text.casefold();matches={};rules={
        'script':('hook','first line','script','wording','shorter','longer','tone'),
        'voice':('voice','speed','slower','faster','pitch','accent'),
        'audio':('music','sound','loud','quiet','volume','sfx'),
        'visuals':('image','picture','visual','background','look','dark','bright','colour','color','style'),
        'scene_plan':('text','caption','font','subtitle','on-screen'),
        'packaging':('title','description','hashtag','keyword'),
    }
    posting=bool(re.search(r'caption\s+for\s+(?:youtube|instagram|tiktok|facebook)',lower))
    for target,words in rules.items():
        found=[word for word in words if word in lower]
        if found:matches[target]=found
    if posting:
        matches['packaging']=['platform caption'];matches.pop('scene_plan',None)
    # Typography references to on-screen wording must not become a narration edit.
    if 'on-screen' in lower and 'wording' not in lower:matches.pop('script',None)
    targets=list(matches);guessed=False
    if not targets:targets=['script'];guessed=True
    return {'targets':targets,'keywords':matches,'guessed':guessed,'reason':'No specific keywords; guessed script. Rephrase or choose a stage if this is wrong.' if guessed else 'Matched '+', '.join(f'{key}: {"/".join(value)}' for key,value in matches.items()),'classifier_targets':[a.get('target') for a in classified or []]}


def voice_override(text: str,current: dict,config: Any) -> dict:
    value={key:item for key,item in current.items() if key in {'voice','instruct'}}
    value['instruct']=text.strip() or value.get('instruct',config.tts.instruct)
    return value


def audio_override(text: str,current: dict,config: Any) -> dict:
    value=dict(current);lower=text.casefold();field='sfx_volume_db' if 'sfx' in lower else 'music_volume_db';base=config.sfx.volume_db if field.startswith('sfx') else config.music.volume_db
    gain=float(value.get(field,base));step=config.feedback.volume_step_db
    if any(word in lower for word in ('louder','loud','increase','up')):gain+=step
    if any(word in lower for word in ('quieter','quiet','lower','down','softer')):gain-=step
    value[field]=max(config.feedback.music_min_db,min(config.feedback.music_max_db,gain))
    if any(word in lower for word in ('different','another','change','next','new music')):value['music_reroll']=int(value.get('music_reroll',0))+1
    return value
