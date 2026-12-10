"""Owner-authoritative narration checks; formatting must preserve word order."""
import math
import re
from difflib import SequenceMatcher
from typing import Any
import jsonschema
from guideforge.config import Config
from guideforge.schemas import load_schema
from guideforge.script_checks import script_payload,normalized_words,word_count,word_targets,hook_problems,speakability_problems


def owner_sentence_count(text: str) -> int:
    return len([part for part in re.split(r'[.!?]+(?:\s|$)',text) if part.strip()])


def check_owner_script(data: dict[str,Any], owner: str, config: Config) -> tuple[list[str],list[str]]:
    if not isinstance(data,dict): return ['Owner script reply must be an object'],[]
    raw=script_payload(data)
    errors=list(jsonschema.Draft202012Validator(load_schema('script')).iter_errors(raw))
    if errors: return ['Script schema: '+e.message for e in errors],[]
    beats=raw['beats'];kinds=[beat['kind'] for beat in beats]
    short=owner_sentence_count(owner)<=2 and kinds in (['hook'],['hook','closer'])
    problems=[];warnings=[]
    if not short and (not kinds or kinds[0]!='hook' or kinds[-1]!='closer' or kinds.count('hook')!=1 or kinds.count('closer')!=1 or any(k!='tip' for k in kinds[1:-1]) or not 1<=kinds.count('tip')<=8):
        problems.append('Owner mode needs one hook, one to eight tips, then one closer; one or two owner sentences may use hook-only or hook plus closer')
    if len({b['id'] for b in beats})!=len(beats) or any(not b['id'].strip() for b in beats): problems.append('Beat ids must be nonempty and unique')
    for beat in beats:
        if not beat['text'].strip(): problems.append(f"Beat {beat['id']} is empty")
        problems.extend(f"Beat {beat['id']}: {p}" for p in speakability_problems(beat['text']))
        if len(beat['emphasis_words'])>3: problems.append(f"Beat {beat['id']} has too many emphasis words")
        normalized=' '+' '.join(normalized_words(beat['text']))+' '
        if any(not normalized_words(e) or ' '+' '.join(normalized_words(e))+' ' not in normalized for e in beat['emphasis_words']): problems.append(f"Beat {beat['id']} has an unspoken emphasis word")
    if beats: problems.extend(hook_problems(beats[0]['text'],config))
    spoken=' '.join(b['text'] for b in beats)
    count=word_count(spoken);_,minimum,maximum=word_targets(config)
    if not minimum<=count<=maximum: warnings.append(f'Owner script length {count} is outside {minimum}..{maximum} words; the owner decides')
    duration=count/config.script.words_per_second
    if duration>config.video.max_seconds:
        cut=math.ceil(count-config.video.max_seconds*config.script.words_per_second)
        problems.append(f'Owner script exceeds video.max_seconds={config.video.max_seconds}; cut at least {cut} words')
    ratio=SequenceMatcher(None,normalized_words(owner),normalized_words(spoken),autojunk=False).ratio()
    if ratio<0.85: problems.append(f'Owner wording/order retained only {ratio:.1%}; at least 85 percent is required')
    return problems,warnings


def format_owner_fake(owner: str, max_hook_words: int, max_beat_words: int = 20) -> dict[str,Any]:
    # Offline mode only splits text; it does not invent a new writing style.
    words=owner.split()
    chunks=[]
    limit=max_hook_words
    while words:
        size=limit if not chunks else max_beat_words
        chunks.append(' '.join(words[:size]));words=words[size:]
    if len(chunks)>1 and len(chunks[-1].split())<4:
        left=chunks[-2].split();right=chunks[-1].split();take=min(4-len(right),max(0,len(left)-4))
        if take:chunks[-2]=' '.join(left[:-take]);chunks[-1]=' '.join(left[-take:]+right)
    if len(chunks)==2 and owner_sentence_count(owner)>2:
        tail=chunks.pop().split()
        middle=max(1,len(tail)//2)
        chunks.extend([' '.join(tail[:middle]),' '.join(tail[middle:])])
    if len(chunks)>10: raise ValueError('Offline owner script needs at most ten beats')
    beats=[]
    for index,text in enumerate(chunks):
        kind='hook' if index==0 else 'closer' if index==len(chunks)-1 else 'tip'
        beats.append({'id':f'owner_{index+1}','kind':kind,'text':text,'claim_ids':[],'emphasis_words':text.split()[:1]})
    return {'title_idea':'Owner script','hook_alternatives':[chunks[0]]*3,'beats':beats}
