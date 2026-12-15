"""Durable, bounded Codex diagnosis and repair routing for pipeline failures."""
import json
from typing import Any
from guideforge.config import redact
from guideforge.core.context import JobContext
from guideforge.core.stage import Stage
from guideforge.db.repo import set_status,now
from guideforge.errors import ApprovalRequired,ConfigError,ImageSafetyError,LLMAuthError,QuotaExceeded
from guideforge.platform_utils import atomic_text
from guideforge.prompts import wrap_untrusted


def failure_details(error: Exception) -> list[dict[str,str]]:
    """Keep captured tool stderr available to diagnosis instead of only an exit code."""
    chain=[];seen=set();current: BaseException | None=error
    while current is not None and id(current) not in seen:
        seen.add(id(current));item={'type':type(current).__name__,'message':str(current)}
        stderr=getattr(current,'stderr',None)
        if isinstance(stderr,str):item['stderr']=stderr[-12000:]
        chain.append(item);current=current.__cause__ or current.__context__
    return redact(chain)


def schedule_recovery(ctx: JobContext,stage: Stage,error: Exception) -> bool:
    settings=ctx.config.recovery
    if not settings.enabled or ctx.config.llm.provider=='fake' or ctx.cancel_requested():return False
    if stage.name in {'publish','review_gate'} or isinstance(error,(ApprovalRequired,ConfigError,ImageSafetyError,LLMAuthError,QuotaExceeded,NotImplementedError,PermissionError)):return False
    key=f'repair-count:{ctx.job_id}:{stage.name}'
    row=ctx.db.execute('SELECT value FROM kv WHERE key=?',(key,)).fetchone();count=int(row[0]) if row else 0
    total=ctx.db.execute('SELECT COALESCE(SUM(CAST(value AS INTEGER)),0) FROM kv WHERE key LIKE ?',(f'repair-count:{ctx.job_id}:%',)).fetchone()[0]
    if count>=settings.max_attempts_per_stage or total>=settings.max_attempts_per_job:return False
    from guideforge.core.registry import get_stages
    stages={item.name:item for item in get_stages()}
    allowed={stage.name};pending=list(stage.reads)
    while pending:
        name=pending.pop()
        if name in allowed or name not in stages:continue
        allowed.add(name);pending.extend(stages[name].reads)
    context={}
    from guideforge.core.pipeline import current_result
    for name in ('ingest','transcribe','understand','research_factcheck','script','scene_plan','voice','visuals','render','qc'):
        if name not in stages:continue
        found=current_result(ctx.db,ctx.job_id,stages[name],ctx.job_dir)
        if not found:continue
        _,result,folder=found
        relative=result.files.get('json') or result.files.get('manifest') or result.files.get('meta') or result.files.get('transcript')
        if relative and (folder/relative).suffix=='.json':context[name]=(folder/relative).read_text(encoding='utf-8')[:18000]
    pins=[dict(row) for row in ctx.db.execute('SELECT key,value FROM kv WHERE key LIKE ?',(f'pin:{ctx.job_id}:%',))]
    schema={'type':'object','properties':{'action':{'type':'string','enum':['retry','blocked']},'retry_from':{'type':'string','enum':sorted(allowed)},'instructions':{'type':'string'},'reason':{'type':'string'}},'required':['action','retry_from','instructions','reason'],'additionalProperties':False}
    prompt='Diagnose and repair this GTA video pipeline failure. Return a repair route and concrete correction instructions. Prefer the smallest affected stage; preserve completed source work, scene IDs, media references and explicit pins. For a spoken-only edit with retained scenes, repair SCRIPT wording to satisfy retained scene keywords, not the images. Do not repeat a failing instruction unchanged. Internet search is available for genuine technical research. Do not invent game facts, bypass validation, remove review, alter quotas/credentials, execute commands or rewrite application code. If correction requires unavailable tools, credentials, source evidence or a code change, return blocked and explain why. A retry must contain actionable corrections for the selected stage, not generic encouragement.\n'
    payload={'failed_stage':stage.name,'error':str(error),'details':failure_details(error),'attempt':count+1,'context':context,'pins':pins,'owner_feedback':(ctx.job_dir/'redo/script.txt').read_text(encoding='utf-8') if (ctx.job_dir/'redo/script.txt').is_file() else ''}
    ctx.report_progress(f'{stage.name}: asking Codex to diagnose and repair automatically ({count+1}/{settings.max_attempts_per_stage})')
    with ctx.db:ctx.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(key,str(count+1)))
    decision=ctx.complete('pipeline_repair',prompt+wrap_untrusted('failure context',json.dumps(redact(payload),ensure_ascii=False)),schema=schema,search=True).json
    import jsonschema
    jsonschema.validate(decision,schema)
    folder=ctx.job_dir/'repairs';folder.mkdir(exist_ok=True)
    audit={'time':now(),'failed_stage':stage.name,'error':str(redact(str(error))),**decision}
    with (folder/'history.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(audit,ensure_ascii=False)+'\n')
    if decision['action']=='blocked':
        ctx.report_progress('Automatic repair needs help: '+decision['reason']);return False
    target=decision['retry_from']
    if not decision['instructions'].strip():return False
    atomic_text(folder/f'{target}.json',json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
    with ctx.db:
        ctx.db.execute('DELETE FROM kv WHERE key=?',(f'pin:{ctx.job_id}:{target}',))
        ctx.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(f'invalidate:{ctx.job_id}:{target}','automatic repair'))
        ctx.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(f'resume:{ctx.job_id}',target))
        ctx.db.execute('DELETE FROM approvals WHERE job_id=?',(ctx.job_id,))
        set_status(ctx.db,ctx.job_id,'queued',target)
    ctx.report_progress('Automatic repair queued from '+target+': '+decision['reason'])
    return True
