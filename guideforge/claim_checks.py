"""Deterministic claim selection and usability, independent of the LLM."""
from typing import Any
from guideforge.config import Config


def select_claims(claims: list[dict[str,Any]], maximum: int) -> list[dict[str,Any]]:
    ranks={'high':0,'medium':1,'low':2}
    return sorted(claims,key=lambda claim:ranks.get(claim['confidence'],3))[:maximum]


def filter_claims(claims: list[dict[str,Any]], checked: dict[str,Any], config: Config) -> tuple[list[dict[str,Any]],list[dict[str,Any]],list[str]]:
    usable=[]
    dropped=[]
    warnings=[]
    if not checked['could_search']:
        warnings.append('Web search was not available; no claim was independently confirmed')
    by_id: dict[str,list[dict[str,Any]]]={}
    for item in checked['checked']:
        by_id.setdefault(item['claim_id'],[]).append(item)
    for claim in claims:
        entries=by_id.get(claim['id'],[])
        entry=entries[0] if len(entries)==1 else {'verdict':'unverifiable','note':'Missing or duplicate verification result','source_urls':[]}
        verdict=entry['verdict'] if checked['could_search'] else 'unverifiable'
        reason=entry['note']
        unverified=verdict=='unverifiable'
        allowed=verdict=='confirmed' or (unverified and config.factcheck.allow_unverified_high_confidence and claim['confidence']=='high')
        if claim['type'] in {'opinion','other'}:
            allowed=False
            reason='Opinions and other-type claims are not usable tips'
        if allowed:
            usable.append({key:claim[key] for key in ('id','claim','type','time_s')}|{'unverified':unverified,'source_urls':entry['source_urls'][:3]})
        else:
            dropped.append({'id':claim['id'],'claim':claim['claim'],'verdict':verdict,'note':reason})
    return usable,dropped,warnings


def cancellation_reason(understand: dict[str,Any], usable_count: int, config: Config, *, owner_script_present: bool = False) -> str | None:
    for flag in understand['risk_flags']:
        if flag in {'mod_or_cheat_tool','real_world_harm','explicit_content'}:
            return 'Blocked by risk flag: '+flag
    minimum=config.factcheck.min_usable_claims_by_style.get(config.style.active,config.factcheck.min_usable_claims)
    if not owner_script_present and usable_count<minimum:
        return f'Not enough verified tips ({usable_count} usable, need {minimum})'
    return None
