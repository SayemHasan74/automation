"""Meaningful script-change verification; unchanged output is never claimed as success."""
import json
from pathlib import Path
from typing import Any


def normalized_text(data: dict) -> str:
    return ' '.join(' '.join(beat['text'] for beat in data.get('beats',[])).casefold().split())


def edit_fraction(left: str,right: str) -> float:
    if not left:return 1.0 if right else 0.0
    if len(left)>len(right):left,right=right,left
    previous=list(range(len(left)+1))
    for row,char in enumerate(right,1):
        current=[row]
        for col,other in enumerate(left,1):current.append(min(current[-1]+1,previous[col]+1,previous[col-1]+(char!=other)))
        previous=current
    return previous[-1]/max(1,len(left),len(right))


def verify_script_feedback(ctx: Any,raw: dict,prompt: str,schema: dict,validate: Any) -> tuple[dict,list[str]]:
    feedback=ctx.job_dir/'redo/script.txt'
    if not feedback.is_file():return raw,[]
    rows=ctx.db.execute("SELECT version FROM job_stages WHERE job_id=? AND stage='script' AND status='done' ORDER BY version DESC",(ctx.job_id,)).fetchall()
    old=next((ctx.job_dir/'05_script'/f"v{row['version']}"/'script.json' for row in rows if (ctx.job_dir/'05_script'/f"v{row['version']}"/'script.json').is_file()),None)
    if old is None:return raw,[]
    prior=json.loads(old.read_text(encoding='utf-8'))
    if edit_fraction(normalized_text(prior),normalized_text(raw))>.05:return raw,[]
    if ctx.config.llm.provider!='fake':
        repaired=ctx.complete('script',prompt+'\nYour output ignored the feedback. Apply it: the normalised text edit distance must exceed 5 percent. Keep all factual and ownership rules.\nPrevious output: '+json.dumps(raw),schema=schema).json
        if isinstance(repaired,dict) and not validate(repaired):raw=repaired
    if edit_fraction(normalized_text(prior),normalized_text(raw))<=.05:return raw,['no_change: script wording changed by at most 5 percent; rephrase or choose another stage']
    return raw,[]
