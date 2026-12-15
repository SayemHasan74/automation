"""Pure spoken-script checks and deterministic word/time calculations."""
import math
import unicodedata
from copy import deepcopy
from typing import Any
import jsonschema
from guideforge.config import Config
from guideforge.schemas import load_schema


def normalized_words(text: str) -> list[str]:
    return ''.join(c for c in text.lower() if c.isalnum() or c.isspace()).split()


def word_count(text: str) -> int:
    return len(normalized_words(text))


def word_targets(config: Config) -> tuple[int,int,int]:
    target=round(config.video.target_seconds*config.script.words_per_second)
    maximum=math.floor(config.video.max_seconds*config.script.words_per_second) if config.style.active in config.script.allow_longer_by_style else math.floor(target*(1+config.script.tolerance))
    return target,math.ceil(target*(1-config.script.tolerance)),maximum


def validation_config(config: Config, fake: bool = False) -> Config:
    result=config.model_copy(deep=True)
    result.scene_plan.max_scene_sec=result.scene_plan.max_scene_sec_by_style.get(result.style.active,result.scene_plan.max_scene_sec)
    result.script.min_tips=result.script.min_tips_by_style.get(result.style.active,result.script.min_tips)
    if fake:
        result.video.target_seconds=max(1,round(45/result.script.words_per_second))
    return result


def script_payload(data: dict[str,Any]) -> dict[str,Any]:
    result=deepcopy(data)
    for key in ('hook','word_count','est_seconds','beat_word_counts','fake','mode'):
        result.pop(key,None)
    return result


def shared_phrases(script: str, sources: list[str], maximum: int) -> list[str]:
    size=maximum+1
    words=normalized_words(script)
    candidates={tuple(words[i:i+size]) for i in range(max(0,len(words)-size+1))}
    matched: set[str]=set()
    for source in sources:
        words=normalized_words(source)
        for index in range(max(0,len(words)-size+1)):
            window=tuple(words[index:index+size])
            if window in candidates:
                matched.add(' '.join(window))
    return sorted(matched)


def hook_problems(text: str, config: Config) -> list[str]:
    words=normalized_words(text)
    problems=[]
    if len(words)>config.script.max_hook_words:
        problems.append(f'Hook has {len(words)} words; maximum is {config.script.max_hook_words}')
    for opener in config.script.banned_openers:
        prefix=normalized_words(opener)
        if prefix and words[:len(prefix)]==prefix:
            problems.append(f'Hook starts with banned opener: {opener}')
    return problems


def speakability_problems(text: str) -> list[str]:
    problems=[]
    if any(ord(c)>0x1F000 or 0x2700<=ord(c)<=0x27BF for c in text):
        problems.append('Text contains emoji or dingbats')
    if any(item in text.lower() for item in ('#','http','www.','*','_','`','@')):
        problems.append('Text contains a hashtag, link, markup or mention')
    if any(c in '$%&+=' or unicodedata.category(c).startswith('S') for c in text):
        problems.append('Write symbols such as dollars and percent as spoken words')
    return problems


def check_script(data: dict[str,Any], claims: list[dict[str,Any]], transcript: str, caption: str, config: Config, *, narration_policy: dict[str,Any] | None = None) -> list[str]:
    if not isinstance(data,dict):
        return ['Script must be a JSON object']
    raw=script_payload(data)
    errors=list(jsonschema.Draft202012Validator(load_schema('script')).iter_errors(raw))
    if errors:
        return ['Script schema: '+error.message for error in errors]
    problems=[]
    beats=raw['beats']
    kinds=[beat['kind'] for beat in beats]
    if not beats or kinds[0]!='hook' or kinds[-1]!='closer' or kinds.count('hook')!=1 or kinds.count('closer')!=1 or any(k!='tip' for k in kinds[1:-1]):
        problems.append('Use exactly one opening hook, consecutive tips, then exactly one final closer')
    tips=kinds.count('tip')
    if not config.script.min_tips<=tips<=config.script.max_tips:
        problems.append(f'Need {config.script.min_tips} to {config.script.max_tips} tip beats; got {tips}')
    ids=[beat['id'] for beat in beats]
    if len(set(ids))!=len(ids) or any(not value.strip() for value in ids):
        problems.append('Beat ids must be nonempty and unique')
    available={claim['id'] for claim in claims}
    for beat in beats:
        if beat['kind']=='tip' and not beat['claim_ids']:
            problems.append(f"Tip {beat['id']} must cite at least one usable claim")
        if any(identity not in available for identity in beat['claim_ids']):
            problems.append(f"Beat {beat['id']} cites an unknown usable claim")
        if not beat['text'].strip():
            problems.append(f"Beat {beat['id']} is empty")
        problems.extend(f"Beat {beat['id']}: {problem}" for problem in speakability_problems(beat['text']))
        if len(beat['emphasis_words'])>3:
            problems.append(f"Beat {beat['id']} has more than three emphasis words")
        text=' '+ ' '.join(normalized_words(beat['text']))+' '
        for emphasis in beat['emphasis_words']:
            if not normalized_words(emphasis) or ' '+' '.join(normalized_words(emphasis))+' ' not in text:
                problems.append(f"Emphasis {emphasis!r} does not appear in beat {beat['id']}")
    if beats:
        hook_config=config
        if narration_policy:
            hook_config=config.model_copy(deep=True)
            hook_config.script.max_hook_words=narration_policy.get('hook_max_words',hook_config.script.max_hook_words)
            allowed=narration_policy.get('allowed_hook_openers',[])
            hook_config.script.banned_openers=[value for value in hook_config.script.banned_openers if value not in allowed]
        problems.extend(hook_problems(beats[0]['text'],hook_config))
    if narration_policy and narration_policy.get('enabled'):
        from guideforge.car_guide import narration_problems
        problems.extend(narration_problems(raw,narration_policy))
    spoken=' '.join(beat['text'] for beat in beats)
    count=word_count(spoken)
    _,minimum,maximum=word_targets(config)
    if not minimum<=count<=maximum:
        problems.append(f'Total spoken words {count} must be between {minimum} and {maximum}')
    if count/config.script.words_per_second>config.video.max_seconds:
        problems.append(f'Estimated narration exceeds video.max_seconds={config.video.max_seconds}')
    for phrase in shared_phrases(spoken,[transcript,caption],config.script.max_shared_run):
        problems.append(f'Originality: shared phrase: {phrase}')
    return problems
