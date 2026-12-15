"""Shared artifact readers, writers and bounded structured-draft repair."""
import json
import logging
from pathlib import Path
from typing import Any, Callable
from guideforge.core.context import JobContext
from guideforge.core.stage import StageResult
from guideforge.errors import ValidationFailure
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.script_checks import word_count


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def stage_json(ctx: JobContext, name: str, key: str) -> Any:
    result=ctx.previous(name)
    if key not in result.files and result.status=='skipped':
        if name=='understand': return result.data
        if name=='research_factcheck': return []
        if name=='transcribe': return {'segments':[],'words':[],'language':'','language_probability':None}
        return {'description':''}
    return read_json(ctx.stage_dir(name)/result.files[key])


def owner_inputs(job_dir: Path, stage: str) -> tuple[str,str]:
    files=(job_dir/'notes.txt',job_dir/'redo'/f'{stage}.txt')
    return tuple(path.read_text(encoding='utf-8') if path.is_file() else '' for path in files)


def prior_script(ctx: JobContext) -> str:
    if not (ctx.job_dir/'redo/script.txt').is_file():
        return ''
    rows=ctx.db.execute("SELECT version FROM job_stages WHERE job_id=? AND stage='script' AND status IN ('done','skipped') ORDER BY version DESC",(ctx.job_id,)).fetchall()
    for row in rows:
        folder=ctx.job_dir/'05_script'/f"v{row['version']}"
        if (folder/'.done').is_file() and (folder/'script.json').is_file():
            return '\n\n'.join(beat['text'] for beat in read_json(folder/'script.json')['beats'])
    return ''


def extracted_frames(understand: dict[str,Any], folder: Path, result: StageResult) -> list[dict[str,Any]]:
    moments=sorted((moment for moment in understand['key_moments'] if moment['needs_screenshot']),key=lambda item:item['importance'],reverse=True)
    frames=[]
    seen=set()
    for index,moment in enumerate(moments,1):
        aliases=any(key.startswith('source_frame_') for key in result.files)
        relative=result.files.get('source_frame_'+sanitize_name(moment['id'])) if aliases else result.files.get(f'key_{index}')
        if relative and (folder/relative).is_file() and moment['id'] not in seen:
            frames.append({key:moment[key] for key in ('id','time_s','description')}|{key:moment[key] for key in ('kind','zoom_rank','shot_role','vehicle_visibility','quality_score','map_marker_visible') if key in moment}|{'file':relative,'navigation_selected':moment['id'] in understand.get('map_location',{}).get('reference_moment_ids',[])})
            seen.add(moment['id'])
    return frames


def draft_with_repair(ctx: JobContext, task: str, prompt: str, schema: dict[str,Any], validate: Callable[[dict[str,Any]],list[str]], *, repair_attempts: int = 1, images: list[Path] | None = None, search: bool = False) -> dict[str,Any]:
    current_prompt=prompt
    options: dict[str,Any]={'schema':schema}
    if images:options['images']=images
    if search:options['search']=True
    for attempt in range(repair_attempts+1):
        result=ctx.complete(task,current_prompt,**options)
        data=result.json
        problems=validate(data) if isinstance(data,dict) else ['Reply must be a JSON object']
        if not problems:return data
        logger=getattr(ctx,'logger',logging.getLogger('guideforge.app'))
        if attempt==repair_attempts:
            logger.error('%s still failed validation after %s rewrite calls: %s',task,repair_attempts,'; '.join(problems))
            raise ValidationFailure(problems)
        logger.info('%s validation needs correction; calling Codex for rewrite %s/%s: %s',task,attempt+1,repair_attempts,'; '.join(problems))
        current_prompt=prompt+'\n\nREWRITE ATTEMPT '+str(attempt+1)+' OF '+str(repair_attempts)+'. Your previous draft failed these checks:\n'+'\n'.join('- '+problem for problem in problems)+'\nPrevious JSON:\n'+json.dumps(data,ensure_ascii=False)
        if task=='script':
            current_prompt+='\nRevise the COMPLETE script. Count every spoken word across all beat text fields before returning. Aim for the target rather than the lower edge. If too short, expand the actual source-supported location, approach and interaction steps using the supplied evidence. Do not invent facts, repeat yourself or add generic filler. Preserve the hook and supported claim IDs.'
            current_prompt+='\nIf narration describes the player, footage or video, rewrite those lines as direct instructions to the viewer. For example, The player opens the door becomes Open the door. Keep the supported action and location; remove the commentary framing. Return the complete corrected JSON, not an explanation or a refusal.'
    raise ValidationFailure(['No valid draft was returned'])


def write_factcheck(folder: Path, raw: dict[str,Any], claims: list[dict[str,Any]], usable: list[dict[str,Any]], dropped: list[dict[str,Any]], warnings: list[str]) -> StageResult:
    lookup={claim['id']:claim for claim in claims}
    notes={item['claim_id']:item['note'] for item in raw['checked']}
    lines=['# Fact check','',*warnings,'']
    for claim in usable:
        lines.append(f"- {'UNVERIFIED' if claim['unverified'] else 'CONFIRMED'} {claim['id']}: {claim['claim']} — {notes.get(claim['id'],'')}")
        lines.extend('  '+url for url in claim['source_urls'])
    lines.extend(f"- DROPPED {claim['id']}: {claim['claim']} — {claim['note']}" for claim in dropped)
    atomic_text(folder/'factcheck.json',json.dumps(raw,indent=2,ensure_ascii=False))
    atomic_text(folder/'claims_usable.json',json.dumps(usable,indent=2,ensure_ascii=False))
    atomic_text(folder/'factcheck.md','\n'.join(lines)+'\n')
    return StageResult(data={'usable_count':len(usable),'dropped_count':len(dropped),'unverified_count':sum(c['unverified'] for c in usable)},files={'json':'factcheck.json','claims':'claims_usable.json','summary':'factcheck.md'},warnings=warnings)


def write_script(folder: Path, raw: dict[str,Any], words_per_second: float, *, fake: bool, mode: str = 'generated', warnings: list[str] | None = None) -> StageResult:
    text='\n\n'.join(beat['text'] for beat in raw['beats'])
    counts={beat['id']:word_count(beat['text']) for beat in raw['beats']}
    count=sum(counts.values())
    data={**raw,'hook':raw['beats'][0]['text'],'word_count':count,'est_seconds':count/words_per_second,'beat_word_counts':counts,'fake':fake,'mode':mode}
    lines=[f"# {raw['title_idea']}",'',f'Mode: {mode}',*('Warning: '+warning for warning in (warnings or [])),f"Words: {count}; estimated seconds: {data['est_seconds']:.2f}",'','## Hook alternatives','',*('- '+item for item in raw['hook_alternatives']),'']
    for beat in raw['beats']:
        lines.extend([f"## {beat['id']} — {beat['kind']}",'',beat['text'],'',f"Claims: {', '.join(beat['claim_ids']) or 'none'}; words: {counts[beat['id']]}; estimated seconds: {counts[beat['id']]/words_per_second:.2f}",''])
    atomic_text(folder/'script.json',json.dumps(data,indent=2,ensure_ascii=False))
    atomic_text(folder/'script.txt',text+'\n')
    atomic_text(folder/'script.md','\n'.join(lines))
    return StageResult(data={'hook':data['hook'],'word_count':count,'est_seconds':data['est_seconds'],'text':text,'fake':fake,'mode':mode},files={'json':'script.json','text':'script.txt','summary':'script.md'},warnings=warnings or [])


def write_scene_plan(folder: Path, plan: dict[str,Any], warnings: list[str], *, fake: bool) -> StageResult:
    plan={**plan,'fake':fake}
    lines=['# Scene plan','',f"Music mood: {plan['music_mood']}",'','| Scene | Seconds | Layout | Source | Camera | Text | Transition | SFX |','| --- | ---: | --- | --- | --- | --- | --- | --- |']
    def cell(value: str) -> str:
        return value.replace('|','/').replace('\n',' ')
    for scene in plan['scenes']:
        lines.append('| '+' | '.join(cell(value) for value in [scene['id'],f"{scene['est_seconds']:.2f}",scene['layout'],scene['visual']['source'],scene['camera']['move'],', '.join(item['text'] for item in scene['text_stack']),scene['transition_out'],scene['sfx']])+' |')
    lines.extend(['',*('- Warning: '+warning for warning in warnings)])
    atomic_text(folder/'scene_plan.json',json.dumps(plan,indent=2,ensure_ascii=False))
    atomic_text(folder/'scene_plan.md','\n'.join(lines)+'\n')
    return StageResult(data={'scene_count':len(plan['scenes']),'est_seconds':sum(scene['est_seconds'] for scene in plan['scenes']),'fake':fake},files={'json':'scene_plan.json','summary':'scene_plan.md'},warnings=warnings)
