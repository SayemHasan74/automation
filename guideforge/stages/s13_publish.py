"""Approved, isolated per-platform exports or API uploads with duplicate guards."""
import json
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage,StageResult
from guideforge.core.quota import Quota
from guideforge.db.repo import get_job,now
from guideforge.errors import ApprovalRequired
from guideforge.providers.base import PostPackage
from guideforge.providers.registry import get_provider
from guideforge.publishing import validate_targets
from guideforge.platform_utils import atomic_text
from guideforge.config import redact


def register(registry: StageRegistry) -> None:
    @registry.register
    class PublishStage(Stage):
        name='publish';order=13;version='1';reads=['packaging','qc'];uses_llm=False;uses_style=False
        config_keys=('publish','review','platforms.enabled')
        def run(self,ctx: JobContext) -> StageResult:
            approval=ctx.db.execute('SELECT targets_json FROM approvals WHERE job_id=?',(ctx.job_id,)).fetchone()
            if ctx.config.review.required and (approval is None or get_job(ctx.db,ctx.job_id)['status'] not in {'approved','publishing','published'}):raise ApprovalRequired('Publish requires explicit human approval')
            targets=json.loads(approval[0]) if approval else [{'platform':p,'mode':'export'} for p in ctx.config.platforms.enabled]
            if ctx.dry_run:targets=[{'platform':t['platform'],'mode':'export'} for t in targets]
            targets=validate_targets(targets,ctx.config);packages={p['platform']:p for p in ctx.previous('packaging').data['packages']};posts=[]
            video=ctx.stage_dir('render')/ctx.previous('render').files['video'];qc=ctx.previous('qc');cover=ctx.stage_dir('qc')/qc.files['cover_1'] if 'cover_1' in qc.files else (ctx.stage_dir('visuals')/ctx.previous('visuals').files['cover'] if 'cover' in ctx.previous('visuals').files else None)
            for target in targets:
                if ctx.cancel_requested():break
                platform,mode=target['platform'],target['mode']
                existing=ctx.db.execute("SELECT * FROM posts WHERE job_id=? AND platform=? AND status='ok'",(ctx.job_id,platform)).fetchone()
                if existing and mode!='export' and not ctx.force_publish:
                    posts.append({**dict(existing),'skipped':True});continue
                try:
                    if mode!='export':Quota(ctx.db,ctx.config).check_and_increment('upload')
                    provider=get_provider('publish','export',export_dir=ctx.job_dir.parent.parent/'exports'/ctx.job_id) if mode=='export' else get_provider('publish',platform,config=ctx.config,root=ctx.root,progress=ctx.report_progress)
                    result=provider.publish(PostPackage(**packages[platform]),video,cover,mode)
                    if mode=='export' and ctx.previous('packaging').files.get('media_disclosure'):
                        source=ctx.stage_dir('packaging')/ctx.previous('packaging').files['media_disclosure']
                        atomic_text(ctx.job_dir.parent.parent/'exports'/ctx.job_id/platform/'media_sources.md',source.read_text(encoding='utf-8'))
                    row={'platform':platform,'mode':mode,'external_id':result.external_id,'url':result.url,'status':'ok' if result.status not in {'failed','error'} else 'failed','notes':result.notes}
                except Exception as exc:
                    ctx.logger.exception('Publishing failed for %s',platform)
                    row={'platform':platform,'mode':mode,'external_id':'','url':'','status':'failed','notes':str(redact(str(exc)))}
                with ctx.db:ctx.db.execute('INSERT INTO posts(job_id,platform,mode,external_id,url,status,created_at,notes) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(job_id,platform,mode) DO UPDATE SET external_id=excluded.external_id,url=excluded.url,status=excluded.status,notes=excluded.notes',(ctx.job_id,platform,mode,row['external_id'],row['url'],row['status'],now(),row['notes']))
                posts.append(row)
                from guideforge.activity import emit
                emit(ctx.job_id,"published",level="success" if row["status"]=="ok" else "error",data={"platform":platform,"result":row["status"]})
            from guideforge.topics import record_topic
            for raw in packages.values():
                if raw['title']:record_topic(ctx.db,raw['title'],'post:'+ctx.job_id,get_job(ctx.db,ctx.job_id)['source_url'])
            data={'posts':posts,'success_count':sum(row['status']=='ok' for row in posts)}
            atomic_text(ctx.stage_dir('publish')/'publish.json',json.dumps(data,indent=2,ensure_ascii=False))
            return StageResult(data=data,files={'json':'publish.json'})
