"""Finished stage summaries and human-readable understanding inspection."""
import json
from pathlib import Path
import sqlite3
from rich.console import Console
from guideforge.core.pipeline import current_result
from guideforge.core.registry import get_stages
from guideforge.db.repo import get_job
from guideforge.errors import GuideForgeError


def show_job(db: sqlite3.Connection, job_id: str, data_dir: Path, console: Console, stage_name: str | None = None) -> None:
    job=get_job(db,job_id)
    console.print(f"{job_id}: {job['status']}")
    if job['error']:
        console.print(job['error'])
    folder=data_dir/'jobs'/job_id
    snapshot=folder/'job.json'
    if snapshot.exists():
        meta=json.loads(snapshot.read_text(encoding='utf-8'));choice=meta.get('style_choice',{})
        console.print('Style: '+choice.get('name',job['style_name'])+' — '+choice.get('reason','Saved profile'))
        if meta.get('overrides'):console.print('Job choices: '+json.dumps(meta['overrides'],ensure_ascii=False))
        for warning in meta.get('warnings',[]):console.print('Warning: '+warning)
    found=False
    for stage in get_stages():
        if stage_name and stage.name!=stage_name:
            continue
        current=current_result(db,job_id,stage,folder,require_files=False)
        if current is None:
            continue
        row,result,path=current
        found=True
        if stage_name:
            filename='factcheck.md' if stage_name=='research_factcheck' else f'{stage_name}.md'
            console.print((path/filename).read_text(encoding='utf-8'))
            if stage_name in {'visuals','render'}:
                console.print(str(path/('sheet.jpg' if stage_name=='visuals' else 'render_sheet.jpg')))
            return
        facts=', '.join(f'{key}={result.data[key]}' for key in ('duration_s','word_count','has_speech','topic','claim_count','usable_count','scene_count','est_seconds') if key in result.data)
        console.print(f"{stage.name} v{row['version']}")
        console.print(f"  {facts or result.status}")
        console.print(f"  {path}")
    if stage_name and not found:
        raise GuideForgeError(f"No finished {stage_name} stage for this job")
