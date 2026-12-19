"""One engine service shared by CLI, Telegram and the local HTTP transport."""
import json
import logging
import os
import shutil
import threading
import time
from datetime import datetime,timezone,timedelta
from pathlib import Path
from typing import Any
from filelock import FileLock,Timeout
from guideforge.config import Config,get_config,load_config,merge,redact
from guideforge.paths import ensure_data,repo_root,sanitize_name
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import get_job,set_status,now
from guideforge.platform_utils import atomic_text
from guideforge.activity import emit,scope
from guideforge.server.security import ServiceError,safe_path

class AppService:
    def __init__(self,config: Config | None = None,root: Path | None = None, *, dry_run: bool = False) -> None:
        from guideforge.core.jobs import dry_config
        from guideforge.bot.runner import JobRunner
        from guideforge.bot.scheduler import Scheduler
        from guideforge.bot.messenger import FakeMessenger
        self.root=root or repo_root();self.config=(config or get_config()).model_copy(deep=True);self.dry_run=dry_run
        if dry_run:self.config=dry_config(self.config)
        self.data=ensure_data(self.config,self.root);db=self.db();db.close();self.messenger=FakeMessenger();self.running_logs:dict[str,Any]={};self.cache_lock=threading.Lock();self.runner=JobRunner(self.config,self.root,self.messenger,lambda job:None,execute=self.execute);self.scheduler=Scheduler(self.config,self.root,self.messenger);self.stopped=threading.Event();self.lock=FileLock(self.data/'app.lock',timeout=0);self.running=False;self.bot_connected:bool | None=None;self.server:Any=None
        from guideforge.admin_service import AdminService
        self.management=AdminService(self)
        db=self.db()
        try:self.runner.paused=bool(db.execute("SELECT 1 FROM kv WHERE key='queue:paused' AND value='1'").fetchone())
        finally:db.close()
    def admin(self,action: str,body: dict | None = None,peer: str = '127.0.0.1') -> Any:
        return self.management.call(action,body or {},peer)
    def execute(self,job: str,**options: Any) -> str:
        from collections import deque
        from guideforge.core.pipeline import run_job
        with scope(self.config,self.root,job) as runtime:
            runtime.terminal_ring=deque(maxlen=self.config.dashboard.terminal_ring_lines)
            with self.cache_lock:self.running_logs[job]=runtime
            try:
                if self.dry_run:options['dry_run']=True
                return run_job(job,**options)
            finally:
                with self.cache_lock:self.running_logs.pop(job,None)
    def db(self) -> Any:
        db=connect(self.data/'guideforge.db');migrate(db);return db
    def start(self) -> None:
        if self.running:return
        try:self.lock.acquire()
        except Timeout:raise ServiceError('already_running','Another copy of the app is running.',409)
        from guideforge.progress import interrupted
        interrupted(self.config,self.root);self.running=True;self.runner.start()
        def maintenance() -> None:
            while not self.stopped.wait(30):
                try:
                    with scope(self.config,self.root):self.scheduler.tick()
                except Exception:logging.getLogger('guideforge.app').exception('Scheduled maintenance stopped')
        threading.Thread(target=maintenance,daemon=True,name='GuideForge-service-maintenance').start()
    def stop(self) -> None:
        self.stopped.set();self.runner.stop()
        if self.server:self.server.should_exit=True
        if self.running:self.lock.release();self.running=False
    def event(self,job: str | None,kind: str,**values: Any) -> None:emit(job,kind,config=self.config,root=self.root,**values)
    def queue(self) -> dict:
        db=self.db()
        try:
            rows=[dict(r) for r in db.execute("SELECT id,status,current_stage FROM jobs WHERE status IN ('queued','running','publishing') ORDER BY COALESCE((SELECT value FROM kv WHERE key='queue-front:'||jobs.id),created_at),id")]
            return {'running':self.runner.current,'queued':rows,'paused':self.runner.paused}
        finally:db.close()
    def queue_action(self,action: str) -> dict:
        self.runner.paused=action=='pause'
        db=self.db()
        with db:db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('queue:paused',str(int(self.runner.paused))))
        db.close()
        self.event(None,'queue_paused' if self.runner.paused else 'queue_resumed');return self.queue()
    def state(self) -> dict:
        from guideforge.operations import git_status
        from guideforge.platform_utils import hostname
        from zoneinfo import ZoneInfo
        day=datetime.now(ZoneInfo(self.config.app.timezone)).date().isoformat();db=self.db()
        try:used={r['kind']:r['count'] for r in db.execute('SELECT kind,count FROM usage WHERE day=?',(day,))}
        finally:db.close()
        limits={'video':self.config.limits.max_videos_per_day,'llm_call':self.config.limits.max_llm_calls_per_day,'image_call':self.config.limits.max_images_per_day,'upload':self.config.limits.max_uploads_per_day};queue=self.queue();git=git_status(self.root);next_run=None
        if self.config.schedule.enabled:
            local=datetime.now(ZoneInfo(self.config.app.timezone));hour,minute=map(int,self.config.schedule.time.split(':'));candidate=local.replace(hour=hour,minute=minute,second=0,microsecond=0)
            for _ in range(8):
                if candidate>local and candidate.weekday() in self.config.schedule.weekdays:next_run=candidate.isoformat();break
                candidate+=timedelta(days=1)
        return {'dry_run':self.dry_run,'notifications':self.config.dashboard.notifications,'timezone':self.config.app.timezone,'uptime_seconds':round(time.monotonic()-self.management.started),'machine_name':self.config.bot.machine_name or hostname(),'online':True,'version':'Part 13B','git_commit':git.get('commit'),'runner_status':'paused' if self.runner.paused else 'running' if self.runner.current or self.runner.busy else 'idle','current_job_id':self.runner.current,'queue_length':sum(r['status']=='queued' for r in queue['queued']),'bot_connected':self.bot_connected if self.bot_connected is not None else 'unknown','usage':{key:{'used':used.get(key,0),'limit':limit} for key,limit in limits.items()},'free_disk_bytes':shutil.disk_usage(self.data).free,'schedule':{'enabled':self.config.schedule.enabled,'time':self.config.schedule.time,'next_run':next_run},'schedule_next_run':next_run,'update_available':bool(git.get('updates',0))}
    def job_dir(self,job: str) -> Path:
        db=self.db()
        try:get_job(db,job)
        finally:db.close()
        return safe_path(self.data/'jobs',job)
    def create_job(self,body: dict) -> dict:
        from guideforge.core.jobs import create_job,dry_config
        source=body.get('link') or body.get('source') or body.get('url');script_file=None
        if body.get('file_id'):source=str(self.upload_path(body['file_id'],'video'))
        if source and not str(source).startswith(('http://','https://')):
            if not Path(source).resolve().is_relative_to((self.data/'uploads').resolve()):raise ServiceError('source_file','Upload the video first, then use its upload id.')
        if body.get('script_file_id'):script_file=self.upload_path(body['script_file_id'],'script')
        if body.get('script'):
            from uuid import uuid4
            script_file=self.data/'uploads'/(uuid4().hex+'.txt');atomic_text(script_file,body['script'])
        overrides=dict(body.get('overrides') or {})
        for key in ('voice','rate','pitch','bg','music','font_heading','font_body','model'):
            if key in body:overrides[key]=body[key]
        if 'background' in body:overrides['bg']=body['background']
        job=create_job(source,config=dry_config(self.config) if self.dry_run else self.config,root=self.root,notes=body.get('notes') or body.get('instructions'),script_file=script_file,style=body.get('style'),overrides=overrides,force=bool(body.get('force')),idea_id=body.get('idea_id'),defer_start=True)
        try:
            for item in body.get('media',[]):self.media_add(job,item)
            if body.get('draft_media'):
                from guideforge.draft_inputs import carry_draft_media
                db=self.db()
                try:carry_draft_media(db,job,config=self.config,root=self.root)
                finally:db.close()
            if body.get('frame_count'):
                self.frames(job,{'upload_id':body.get('file_id'),'video':source if not body.get('file_id') else None,'count':body['frame_count'],'pick':'auto'})
        except Exception as exc:
            db=self.db()
            try:set_status(db,job,'failed',error=str(redact(str(exc))))
            finally:db.close()
            raise
        db=self.db()
        try:set_status(db,job,'queued')
        finally:db.close()
        return {'id':job,'job_id':job,'status':'queued'}
    def list_jobs(self,status: str | None = None,style: str | None = None,q: str = '',limit: int = 50,offset: int = 0) -> list[dict]:
        db=self.db()
        try:
            clauses=[];values=[]
            for field,value in [('status',status),('style_name',style)]:
                if value:
                    if field=='status':
                        statuses=value.split(',');clauses.append('status IN ('+','.join('?' for _ in statuses)+')');values.extend(statuses)
                    else:clauses.append(field+'=?');values.append(value)
            if q:clauses.append('(id LIKE ? OR source_url LIKE ? OR id IN (SELECT substr(source,5) FROM known_topics WHERE title LIKE ?))');values.extend(['%'+q+'%']*3)
            rows=[dict(r) for r in db.execute('SELECT * FROM jobs'+(' WHERE '+' AND '.join(clauses) if clauses else '')+' ORDER BY created_at DESC LIMIT ? OFFSET ?',(*values,max(1,min(limit,500)),max(0,offset)))]
        finally:db.close()
        result=[]
        for row in rows:
            # A job's files may have been removed while its publication record is kept.
            if not (self.data/'jobs'/row['id']/'job.json').is_file():continue
            summary=self.job_summary(row['id']);result.append({**row,'title':summary['title'],'style':row['style_name'],'source_label':row['source_url'] or 'Owner script','duration':summary.get('duration'),'created':row['created_at'],'thumbnail_url':summary['quick_links'].get('thumbnail'),'overall_percent':summary['overall_percent'],'pipeline':summary['pipeline']})
        return redact(result)
    def job_summary(self,job: str) -> dict:
        from guideforge.progress import table,backfill
        from guideforge.api import show_job
        value=show_job(job,config=self.config,root=self.root);backfill(job,self.config,self.root);value.update(table(job,self.config,self.root));script=self.artifact(job,'script',missing_ok=True);render=self.artifact(job,'render',missing_ok=True);qc=self.artifact(job,'qc',missing_ok=True);files=self.files(job);video=render.get('files',{}).get('video');thumb=qc.get('files',{}).get('cover_1') or next((r['url'] for r in reversed(files) if r['path'].endswith('cover_1.jpg')),None)
        def plain_error(item: dict) -> None:
            if item.get('error'):item['error']=str(item['error']).strip().splitlines()[-1]
        plain_error(value)
        db=self.db()
        try:
            posts=[dict(row) for row in db.execute('SELECT platform,mode,status,url,notes FROM posts WHERE job_id=?',(job,))]
            invalidated={row[0].split(':')[-1] for row in db.execute('SELECT key FROM kv WHERE key LIKE ?',('invalidate:'+job+':%',))}
            needs_resume=next((row['stage'] for row in value['pipeline'] if row['stage'] in invalidated),None)
            from guideforge.core.pipeline import current_result
            from guideforge.core.registry import get_stages
            for stage in get_stages():
                current=current_result(db,job,stage,self.job_dir(job))
                target=next(row for row in value['pipeline'] if row['stage']==stage.name)
                if current and target['status']!='running':target['version']=current[0]['version']
        finally:db.close()
        for item in [*value.get('stages',[]),*value.get('pipeline',[])]:plain_error(item)
        return {**value,'title':script.get('title_idea') or value['source_url'] or 'Owner script','duration':render.get('duration'),'style_choice':value['snapshot'].get('style_choice'),'overrides':value['snapshot'].get('overrides',{}),'qc':qc,'posts':posts,'needs_resume_from':needs_resume,'last_error':value.get('error'),'resumable_stages':[row['name'] if 'name' in row else row['stage'] for row in value.get('pipeline',[])],'quick_links':{'video':video,'thumbnail':thumb,'files':f'/api/jobs/{job}/files'}}
    def job_action(self,job: str,action: str,body: dict | None = None) -> dict:
        self.job_dir(job);body=body or {}
        if action=='cancel':
            self.runner.cancel(job);self.event(job,'job_cancelled');return {'status':'cancelled'}
        if action in {'retry','resume','run-next'}:
            if body.get('from_stage'):
                from guideforge.core.registry import get_stages
                if body['from_stage'] not in {stage.name for stage in get_stages()}:raise ServiceError('stage','Choose a stage from the pipeline.')
                from guideforge.redo import invalidate_from
                invalidate_from(job,body['from_stage'],config=self.config,root=self.root,queue=False)
            db=self.db()
            try:
                with db:
                    set_status(db,job,'queued')
                    if body.get('from_stage'):db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('resume:'+job,body['from_stage']))
                    if action=='run-next':db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('queue-front:'+job,'0000'))
            finally:db.close()
            self.event(job,'job_resumed');return {'status':'queued'}
        if action=='approve':
            summary=self.job_summary(job)
            if summary.get('needs_resume_from') not in {None,'review_gate','publish'}:raise ServiceError('stale_video','Saved edits need a new video. Re-run from '+summary['needs_resume_from']+' before approval.',409)
            from guideforge.core.jobs import approve_job
            targets=body.get('targets')
            if targets is None:targets=[{'platform':p,'mode':'export'} for p in self.config.platforms.enabled]
            if self.dry_run and any(t.get('mode')!='export' for t in targets):raise ServiceError('dry_run','Dry-run jobs can only export files.',403)
            if any(t.get('mode')=='api_public' for t in targets) and (body.get('confirm_text')!='YES' or not self.config.publish.allow_public):raise ServiceError('public_confirmation','Public posting requires YES and public publishing enabled.',403)
            approve_job(job,targets,config=self.config,root=self.root);self.event(job,'approved',level='success')
            self.runner.submit(lambda:self._publish(job,targets));return {'status':'approved'}
        if action=='redo':
            if (self.job_dir(job)/'owner_edits.json').exists() and (body.get('stage')=='packaging' or any(word in body.get('feedback','').lower() for word in ('title','caption','packaging','description','hashtag'))) and not body.get('overwrite_edits'):raise ServiceError('owner_edits_conflict','Saved text edits exist. Confirm replacement before redoing packaging.',409)
            from guideforge.redo import redo_job
            if body.get('overwrite_edits'):(self.job_dir(job)/'owner_edits.json').unlink(missing_ok=True)
            return redo_job(job,body.get('stage'),feedback=body.get('feedback',''),config=self.config,root=self.root,through='packaging')
        raise ServiceError('unknown_action','That job action is not available.',404)
    def _publish(self,job: str,targets: list[dict]) -> None:
        from guideforge.publishing import publish_job
        with scope(self.config,self.root,job):publish_job(job,targets,config=self.config,root=self.root)
    def artifact(self,job: str,stage: str,missing_ok: bool = False) -> dict:
        from guideforge.job_runtime import open_job
        with open_job(job,config=self.config,root=self.root) as ctx:
            if stage not in ctx.results:
                if missing_ok:return {}
                raise ServiceError('stage_pending','That step has not finished yet.',404)
            result=ctx.results[stage];folder=ctx.directories[stage];json_name=result.files.get('json') or result.files.get('transcript')
            value=json.loads((folder/json_name).read_text(encoding='utf-8')) if json_name else dict(result.data)
            if not isinstance(value,dict):value={'items':value}
            value={**value,'warnings':result.warnings,'files':{key:f'/api/jobs/{job}/files/'+(folder/name).relative_to(ctx.job_dir).as_posix() for key,name in result.files.items()}}
            return value
    def versions(self,job: str) -> list[dict]:
        from guideforge.versions import list_versions
        return list_versions(job,config=self.config,root=self.root)
    def diff(self,job: str,stage: str,a: int,b: int) -> dict:
        from guideforge.changes import job_diff
        report=job_diff(job,stage,a,b,config=self.config,root=self.root)
        for row in report['items']:
            row.update(stage=stage,area=row['item'].split('.')[0],label=row['item'])
            if stage=='visuals' and row['item'].endswith('.image'):
                scene=row['item'].split('.')[0]
                for side,version in [('before',a),('after',b)]:
                    relative=f'08_visuals/v{version}/{scene}/image.png'
                    if (self.job_dir(job)/relative).is_file():row[side+'_url']=f'/api/jobs/{job}/files/'+relative
        return report
    def use_version(self,job: str,body: dict) -> dict:
        from guideforge.versions import use_version
        stale=use_version(job,body['stage'],int(body['version']),config=self.config,root=self.root)
        self.event(job,'job_resumed')
        return {'stale':stale}
    def upload_path(self,identity: str,purpose: str | None = None) -> Path:
        from guideforge.server.uploads import upload_path
        return upload_path(self.data/'uploads',identity,purpose)
    async def upload(self,file: Any,purpose: str) -> dict:
        from guideforge.server.uploads import save_upload
        return await save_upload(file,purpose,self.data/'uploads',self.config.dashboard.max_upload_mb)
    def media(self,job: str) -> list[dict]:
        from guideforge.owner_media import list_media
        return list_media(job,config=self.config,root=self.root)
    def media_add(self,job: str,body: dict) -> list[dict]:
        from guideforge.owner_media import add_media
        path=self.upload_path(body.get('upload_id') or body.get('id'),'image')
        return add_media(job,[path],mode=body.get('mode','as_is'),scene=body.get('scene'),own=body.get('own'),config=self.config,root=self.root)
    def media_edit(self,job: str,file: str,body: dict,delete: bool = False) -> list[dict]:
        from guideforge.owner_media import remove_media,set_media_mode,assign_media
        kwargs={'config':self.config,'root':self.root}
        if delete:return remove_media(job,file,**kwargs)
        if 'mode' in body:set_media_mode(job,file,body['mode'],own=body.get('own',False),**kwargs)
        return assign_media(job,file,body['scene'],**kwargs) if 'scene' in body else self.media(job)
    def frames(self,job: str,body: dict) -> dict:
        from guideforge.video_frames import media_frames
        video=str(self.upload_path(body['upload_id'],'video')) if body.get('upload_id') else body.get('video')
        return media_frames(job,video,count=body.get('count'),every=body.get('every'),pick=body.get('pick','auto'),scenes=body.get('scenes'),config=self.config,root=self.root)
    def files(self,job: str) -> list[dict]:
        folder=self.job_dir(job);result=[]
        for path in sorted(folder.rglob('*')):
            if not path.is_file() or path.is_symlink():continue
            relative=path.relative_to(folder).as_posix()
            try:self.file(job,relative)
            except ServiceError:continue
            result.append({'path':relative,'size':path.stat().st_size,'type':path.suffix.lstrip('.'),'url':f'/api/jobs/{job}/files/{relative}','final_video':path.name=='final.mp4'})
        return result
    def file(self,job: str,relative: str) -> Path:
        path=safe_path(self.job_dir(job),relative)
        if not path.is_file():raise ServiceError('not_found','Choose a file.',404)
        return path
    def open_folder(self,body: dict,remote: str) -> dict:
        from guideforge.server.security import loopback
        kind=body.get('kind');bases={'data':self.data,'assets':self.root/'assets','style':self.root/'style','exports':self.data/'exports','uploads':self.data/'uploads','backups':self.data/'backups','config':self.root/'config'}
        if kind=='job':
            base=self.job_dir(body.get('id',''));path=safe_path(base,body.get('relative') or '')
            if path.is_file():path=path.parent
        elif kind in bases:
            bases[kind].mkdir(parents=True,exist_ok=True)
            path=safe_path(bases[kind],body.get('id') or '',must_exist=True)
        else:raise ServiceError('folder_kind','Choose a job, style, data, assets or exports folder.')
        if not path.is_dir():raise ServiceError('folder_kind','Choose a folder.')
        if loopback(remote):
            from guideforge.platform_utils import open_folder
            open_folder(path);return {'opened':True,'path':str(path)}
        return {'opened':False,'path':str(path),'download_url':f"/api/jobs/{body['id']}/files" if kind=='job' else '/api/assets' if kind=='assets' else '/api/styles'}
    def log_events(self,job: str | None,after: int = 0,limit: int = 1000,global_feed: bool = False) -> list[dict]:
        from guideforge.activity import events
        if job:self.job_dir(job)
        return events(job,after,limit,config=self.config,root=self.root,global_feed=global_feed)
    def terminal(self,job: str | None,after: int = -1,limit: int = 2000,plain: bool = False) -> list[dict]:
        from guideforge.terminal import lines
        path=self.job_dir(job)/'terminal.log' if job else self.data/'logs/app.log'
        if job and not path.exists() and (path.parent/'job.log').is_file():
            from guideforge.terminal import write
            with FileLock(path.parent/'terminal-backfill.lock',timeout=2):
                if not path.exists():write(path,'app',(path.parent/'job.log').read_text(encoding='utf-8',errors='replace'),config=self.config,marker=True)
        with self.cache_lock:runtime=self.running_logs.get(job)
        if runtime and after>=0:
            with runtime.ring_lock:tail=list(runtime.terminal_ring)
            if tail and after>=tail[0]['id']:
                from guideforge.terminal import strip_ansi
                return [{**r,'line':strip_ansi(r['line']) if plain else r['line']} for r in tail if r['id']>after][:max(1,min(limit,10000))]
        return lines(path,after,limit,plain)
    def styles(self,name: str | None = None) -> Any:
        from guideforge.style_profiles import profiles,show_profile
        if name:return show_profile(name,root=self.root)
        result=[]
        for row in profiles(self.root):
            value=show_profile(row['name'],root=self.root);visual=json.loads(value['files']['visual.json']['content']);result.append({**row,'active':row['name']==(self.config.style.default_profile or self.config.style.active),'palette':visual.get('colors',{}),'refs_count':sum(k.startswith('refs/') for k in value['files']),'used_by_sources':sum(r.get('style')==row['name'] for kind in ('sources','searches','mychannels') for r in self.source_action(kind))})
        return result
    def style_action(self,name: str | None,action: str,body: dict) -> dict:
        from guideforge.styles import new_profile,profile_folder
        if action=='new':return {'name':new_profile(body['name'],body.get('from','default'),root=self.root).name}
        if action=='delete':
            if name in {'default',self.config.style.active,self.config.style.default_profile}:raise ServiceError('active_style','Choose another active profile before removing this one.',409)
            from guideforge.discovery import sources
            usage=[row for group in ('profiles','searches') for row in sources(self.root)[group] if row.get('style')==name]
            db=self.db()
            try:
                busy=db.execute("SELECT 1 FROM jobs WHERE style_name=? AND status IN ('queued','running','publishing') LIMIT 1",(name,)).fetchone()
                channel=db.execute("SELECT 1 FROM kv WHERE key LIKE 'mychannel-style:%' AND value=?",(name,)).fetchone()
            finally:db.close()
            if busy or usage or channel:raise ServiceError('style_used','This style is used by an unfinished video or a source. Change that selection before deleting it.',409)
            folder=profile_folder(self.root/'style',name);trash=self.data/'trash'/(now().replace(':','-')+'-'+name);trash.parent.mkdir(exist_ok=True);shutil.move(str(folder),str(trash));return {'trashed':name,'path':str(trash)}
        if action=='activate':return self.settings({'style':{'default_profile':name,'active':name}})
        if action=='from-media':
            from guideforge.stylefrom import style_from_inputs
            inputs=[str(self.upload_path(identity)) for identity in body.get('upload_ids',[])]
            if body.get('link'):inputs.append(body['link'])
            from guideforge.core.jobs import dry_config
            return style_from_inputs(body['name'],inputs,overwrite=body.get('overwrite',False),config=dry_config(self.config) if self.dry_run else self.config,root=self.root)
        if action=='refs':return self.admin('refs',{**body,'name':name})
        raise ServiceError('style_action','That style action is not available.')
    def edit_file(self,kind: str,name: str,file: str,text: str) -> dict:
        from guideforge.editing import edit_file
        return edit_file(self.root,kind,name,file,text)
    def prompt(self,name: str) -> dict:
        path=safe_path(self.root/'prompts',name if name.endswith('.md') else name+'.md');return {'name':name,'content':path.read_text(encoding='utf-8')}
    def assets(self) -> dict:
        from guideforge.api import assets
        from guideforge.assets import list_backgrounds,asset_files
        from guideforge.fonts import resolve_font
        from guideforge.motion_vocab import load_vocab
        from guideforge.core.hashing import load_style
        style,_=load_style(self.root/'style','default');value=assets(root=self.root);value['backgrounds']=list_backgrounds('default',root=self.root);value['fonts']=[p.name for p in (self.root/'assets/fonts').glob('*') if p.is_file() and p.suffix.lower() in {'.woff','.woff2','.ttf','.otf'}];value['selected']=style['visual.json'].get('fonts',{});installed={p.stem for p in asset_files('sfx',self.root)};value['sfx_slots']=[{'name':s,'missing':s not in installed} for s in load_vocab(self.root)['sfx'] if s!='none'];
        profiles=self.styles();warnings=[]
        db=self.db()
        try:recent={row[0] for row in db.execute('SELECT track FROM music_used ORDER BY used_at DESC LIMIT ?', (self.config.audio.music_avoid_repeat_last,))}
        finally:db.close()
        for track in value['music']:track['used_recently']=track['file'] in recent
        for item in value['backgrounds']:
            path=self.root/'assets/backgrounds'/item['file'];item['size']=path.stat().st_size;item['used_by']=[p['name'] for p in profiles if any(b['file']==item['file'] and b['active'] for b in list_backgrounds(p['name'],root=self.root))];item['url']='/api/assets/file/backgrounds/'+item['file']
            if path.suffix.lower() in {'.mp4','.mov','.webm'}:
                try:
                    from guideforge.media import probe
                    item['duration']=probe(path)['duration_s']
                except Exception:item['duration']=None
        for mood in load_vocab(self.root)['music_moods']:
            if mood!='none' and not any(mood in m.get('moods',[]) for m in value['music']):warnings.append('No music tagged '+mood)
        for slot in value['sfx_slots']:
            if slot['missing']:warnings.append('Sound effect '+slot['name']+' is missing')
        licenses=self.root/'assets/fonts/LICENSES.md';value['font_licenses']=licenses.read_text(encoding='utf-8') if licenses.is_file() else 'Check each font’s licence before use.';value['warnings']=warnings
        return value
    def asset_action(self,kind: str,action: str,body: dict) -> Any:
        from guideforge.assets import add_background,add_music,add_sfx,add_font,set_background
        if action=='selection':
            from guideforge.fonts import set_font
            if 'background' in body:set_background(body['background'],body.get('profile'),root=self.root)
            for role in ('heading','body'):
                if body.get(role):set_font(role,body[role],root=self.root)
            return self.assets()
        if kind not in {'backgrounds','music','sfx','fonts'}:raise ServiceError('asset_kind','Choose backgrounds, music, sfx or fonts.')
        if action=='add':
            source=self.upload_path(body['upload_id'],{'backgrounds':None,'music':'audio','sfx':'audio','fonts':'font'}[kind]);functions={'backgrounds':add_background,'music':add_music,'sfx':add_sfx,'fonts':add_font};path=functions[kind](source,body.get('mood') if kind=='music' else body.get('name'),root=self.root,force=body.get('force',False));return {'file':path.name}
        if action=='mood':
            from guideforge.music import set_music_mood
            return set_music_mood(body['file'],body['mood'],root=self.root)
        if action=='delete':
            source=safe_path(self.root/'assets'/kind,body['file']);trash=self.data/'trash'/now().replace(':','-');trash.mkdir(parents=True);shutil.move(str(source),str(trash/source.name));return {'trashed':body['file'],'path':str(trash/source.name)}
        raise ServiceError('asset_action','That asset action is not available.')
    def source_action(self,kind: str,action: str = 'list',body: dict | None = None,index: int | None = None) -> Any:
        from guideforge.discovery import sources,edit_sources,set_source_style
        body=body or {};key={'sources':'profiles','searches':'searches','mychannels':'my_channels'}[kind]
        if action=='list':
            values=sources(self.root)[key]
            if kind=='mychannels':
                db=self.db()
                try:return [{'url':url,'style':(db.execute('SELECT value FROM kv WHERE key=?',('mychannel-style:'+url,)).fetchone() or ['auto'])[0]} for url in values]
                finally:db.close()
            return values
        if action=='sync':
            from guideforge.topics import sync_my_channels
            result=sync_my_channels(config=self.config,root=self.root,extractor=(lambda url:{'entries':[]}) if self.dry_run else None)
            db=self.db()
            try:
                with db:
                    for channel in self.source_action('mychannels'):db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('topic-sync:'+channel['url'],now()))
            finally:db.close()
            return result
        if action=='patch':
            if kind=='mychannels':
                values=sources(self.root)[key]
                if index is None or not 1<=index<=len(values):raise ServiceError('source','Choose an existing channel number.')
                if body['style']!='auto':
                    from guideforge.styles import profile_folder
                    profile_folder(self.root/'style',body['style'])
                db=self.db()
                with db:db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('mychannel-style:'+values[index-1],body['style']))
                db.close();return self.source_action(kind)
            return set_source_style(key,index,body['style'],root=self.root)[key]
        if action=='add' and kind!='searches':
            from urllib.parse import urlparse
            url=urlparse(body.get('url',''))
            if url.scheme not in {'http','https'} or not url.hostname:raise ServiceError('source_url','Enter a full video or channel link starting with https://.')
        return edit_sources(key,'remove' if action=='delete' else 'add',index if action=='delete' else body.get('url') or body.get('query'),style=body.get('style','auto'),root=self.root)[key]
    def schedule(self,body: dict | None = None,action: str = '') -> Any:
        if action=='run-now':
            from guideforge.bot.scheduler import daily_run
            from guideforge.core.jobs import dry_config
            with scope(self.config,self.root):return daily_run(dry_config(self.config) if self.dry_run else self.config,self.root)
        if action=='history':
            db=self.db()
            try:return [dict(r) for r in db.execute('SELECT * FROM schedule_runs ORDER BY day DESC LIMIT 30')]
            finally:db.close()
        if body is not None:self.settings({'schedule':body})
        return self.config.schedule.model_dump()
    def discover(self,body: dict | None = None) -> dict:
        from guideforge.discovery import discover_report
        result=discover_report((body or {}).get('limit'),config=self.config,root=self.root,dry_run=self.dry_run)
        db=self.db()
        try:
            with db:db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('discover:last',json.dumps(result)))
        finally:db.close()
        self.event(None,'discovery_done',message='Discovery finished: '+str(len(result['candidates']))+' candidates.')
        return result
    def ideas(self,action: str = 'list',body: dict | None = None,identity: int | None = None) -> Any:
        from guideforge.urlnorm import normalize_source
        body=body or {};db=self.db()
        try:
            if action=='list':
                rows=[dict(r) for r in db.execute('SELECT * FROM ideas ORDER BY id DESC')]
                for row in rows:
                    seen=db.execute('SELECT title FROM seen_sources WHERE source_key=?',(row['url_key'],)).fetchone();row['title']=seen['title'] if seen else ''
                return rows
            if action=='draft':
                row=db.execute('SELECT * FROM ideas WHERE id=?',(identity,)).fetchone()
                if row is None:raise ServiceError('idea','That idea does not exist.',404)
                values={'source':row['url'] if row['url'].startswith('http') else '', 'notes':body.get('note',row['note']), 'style':body.get('style','auto')}
                if not row['url'].startswith('http'):
                    identity=Path(row['url']).parent.name;file=self.upload_path(identity,'video');values['uploads']=[{'id':identity,'label':file.name,'purpose':'video'}]
                return self.draft(values)
            if action=='patch':
                if not db.execute('SELECT 1 FROM ideas WHERE id=?',(identity,)).fetchone():raise ServiceError('idea','That idea does not exist.',404)
                if 'status' in body and body['status'] not in {'new','dismissed'}:raise ServiceError('idea','Choose new or dismissed.')
                with db:
                    for field in ('note','status'):
                        if field in body:db.execute('UPDATE ideas SET '+field+'=? WHERE id=?',(body[field],identity))
                return {'saved':True}
            if action=='add':
                source=str(self.upload_path(body['upload_id'])) if body.get('upload_id') else body['link'];clean,key,kind=normalize_source(source)
                with db:db.execute("INSERT INTO ideas(url,url_key,source,note,status,created_at) VALUES (?,?,?,?,?,?) ON CONFLICT(url_key) DO NOTHING",(clean,key,body.get('origin','dashboard'),body.get('note',''),'new',now()))
                return {'saved':True}
            if action=='delete':
                with db:db.execute("UPDATE ideas SET status='dismissed' WHERE id=?",(identity,))
                return {'dismissed':True}
            row=db.execute('SELECT * FROM ideas WHERE id=?',(identity,)).fetchone()
            if row is None:raise ServiceError('not_found','That idea was not found.',404)
            result=self.create_job({'source':row['url'],'notes':row['note'],'style':body.get('style'),'idea_id':identity})
            with db:db.execute("UPDATE ideas SET status='queued',job_id=? WHERE id=?",(result['id'],identity))
            return result
        finally:db.close()
    def draft(self,body: dict | None = None) -> dict | None:
        from guideforge.bot import drafts
        from guideforge.draft_inputs import draft_inputs
        db=self.db()
        try:
            if body is not None:
                body=dict(body)
                if body.pop('discard',False):
                    drafts.drop(db);return None
                if 'files_json' in body:raise ServiceError('draft_media','Attach uploaded pictures through the media controls.')
                if drafts.get_draft(db) is None:drafts.start(db)
                saved=draft_inputs(db)
                media=body.pop('media',None);uploads=body.pop('uploads',None);overrides=body.pop('overrides',None)
                if 'frame_count' in body:
                    count=body.pop('frame_count')
                    if count is not None and (type(count) is not int or not 1<=count<=30):raise ServiceError('draft_frames','Choose between 1 and 30 frames.')
                    saved['frame_count']=count
                if media is not None:
                    from guideforge.owner_media import validate_image,MODES
                    proposed=[]
                    for row in media:
                        if row.get('upload_id'):file=self.upload_path(row['upload_id'],'image')
                        elif type(row.get('draft_index')) is int and 0<=row['draft_index']<len(saved['media']):file=Path(saved['media'][row['draft_index']]['file'])
                        else:raise ServiceError('draft_media','Choose an uploaded picture.')
                        mode=row.get('mode','as_is');own=bool(row.get('own',False))
                        if mode not in MODES or (mode=='as_is' and not own):raise ServiceError('draft_media','Only your own footage may be used as is. Restyle third-party frames.')
                        validate_image(file,self.config)
                        proposed.append({'file':str(file),'upload_id':row.get('upload_id'),'mode':mode,'own':own,'origin':'owner','scene':None})
                    if len(proposed)>self.config.media.max_images_per_job:raise ServiceError('draft_media','Too many draft images.')
                    saved['media']=proposed
                if uploads is not None:
                    for row in uploads:self.upload_path(row['id'],row['purpose'])
                    saved['uploads']=uploads
                if overrides is not None:
                    allowed={'voice','rate','pitch','bg','music','font_heading','font_body'}
                    if set(overrides)-allowed or any(not isinstance(v,str) for v in overrides.values()):raise ServiceError('draft_override','Choose valid draft settings.')
                    saved['overrides']=overrides
                drafts.set_fields(db,**body,files_json=json.dumps(saved))
            return drafts.get_draft(db)
        finally:db.close()
    def config_schema(self) -> dict:
        local=self.root/'config/local.json';return {'schema':Config.model_json_schema(),'values':redact(self.config.model_dump()),'local_overrides':redact(json.loads(local.read_text(encoding='utf-8'))) if local.exists() else {},'environment_keys':[key[12:].lower().replace('__','.') for key in os.environ if key.startswith('GUIDEFORGE__')],'defaults':json.loads((self.root/'config/default.json').read_text(encoding='utf-8'))}
    def settings(self,body: dict) -> dict:
        update=dict(body);confirm=update.pop('confirm_text',None)
        if update.get('publish',{}).get('allow_public') is True and confirm!='YES':raise ServiceError('public_confirmation','Type YES before enabling public publishing.',403)
        if any(key.lower() in {'token','api_key','password','secret'} for key in update):raise ServiceError('secrets','Save secrets in .env instead.')
        try:merged=Config.model_validate(merge(self.config.model_dump(),update))
        except Exception as exc:
            from pydantic import ValidationError
            if isinstance(exc,ValidationError):raise ServiceError('validation','; '.join('Check '+'.'.join(map(str,e['loc']))+': '+e['msg'] for e in exc.errors(include_input=False))) from None
            raise
        from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
        from datetime import datetime
        try:ZoneInfo(merged.app.timezone)
        except (ZoneInfoNotFoundError,ValueError):raise ServiceError('validation','Check app.timezone: enter a valid time zone such as Asia/Dhaka.') from None
        try:datetime.strptime(merged.schedule.time,'%H:%M')
        except ValueError:raise ServiceError('validation','Check schedule.time: use a 24-hour time such as 19:00.') from None
        local=self.root/'config/local.json';old=json.loads(local.read_text(encoding='utf-8')) if local.exists() else {};atomic_text(local,json.dumps(merge(old,update),indent=2)+'\n')
        # Keep the live connection and folders together until the requested restart.
        merged.app.data_dir=self.config.app.data_dir
        self.config=merged;self.runner.config=merged;self.scheduler.config=merged;return self.config_schema()
    def models(self,task: str | None = None,body: dict | None = None,test: bool = False) -> Any:
        from guideforge.models import effective_model,update_local,smoke_test
        if task:
            if task not in type(self.config.llm.models).model_fields:raise ServiceError('model_task','Choose a model task from the list.')
            if test:
                if self.dry_run:return {'ok':True,'detail':'Offline fake-provider check passed; no real model or login was contacted.'}
                from io import StringIO
                from rich.console import Console
                output=StringIO();ok=smoke_test(self.config,(body or {}).get('name') or effective_model(self.config,task)[0],Console(file=output),root=self.root);return {'ok':ok,'detail':redact(output.getvalue())}
            update_local(self.config,task=task,name=(body or {})['name'],root=self.root);self.config.llm.models.__setattr__(task,body['name'])
            if body['name'] and body['name'] not in self.config.llm.model_choices:self.settings({'llm':{'model_choices':[*self.config.llm.model_choices,body['name']]}})
        return {**{key:dict(zip(('model','source'),effective_model(self.config,key))) for key in type(self.config.llm.models).model_fields},'choices':list(self.config.llm.model_choices)}
    def health(self) -> list[dict]:
        return self.admin('health')
    def auth(self) -> dict:
        from guideforge.auth import auth_status
        return redact(auth_status(self.config,self.root))
    def maintenance(self,action: str,body: dict | None = None) -> dict:
        if self.runner.current or self.runner.busy:raise ServiceError('busy','Wait until the current job finishes.',409)
        if action=='backup':
            from guideforge.operations import backup
            path=backup(self.config,self.root);self.event(None,'backup_done');return {'path':str(path)}
        if action=='cleanup':
            from guideforge.cleanup import cleanup
            db=self.db()
            try:files,size=cleanup(self.data,db,(body or {}).get('days',self.config.cleanup.keep_source_days),dry_run=True,keep_job_days=self.config.cleanup.keep_job_days)
            finally:db.close()
            paths=[]
            if not (body or {}).get('dry_run',False):
                for file in files:
                    if file.exists():paths.append(self.management.trash(file))
            return {'files':[str(p) for p in files],'bytes':size,'trash':paths}
        if action=='clear-cache':
            from guideforge.locking import pipeline_lock
            with pipeline_lock(self.data):
                cache=self.data/'cache'
                from guideforge.cleanup import path_size
                freed=path_size(cache);self.management.trash(cache);cache.mkdir()
            return {'cleared':True,'freed_bytes':freed}
        raise ServiceError('maintenance','Choose backup, cleanup or clear-cache.')
    def updates(self,apply: bool = False) -> dict:
        from guideforge.operations import git_status,update
        if not apply:return git_status(self.root)
        if self.runner.current or self.runner.busy:raise ServiceError('busy','Finish the running job before updating.',409)
        with scope(self.config,self.root):return {'result':update(self.config,self.root)}
    def edit_job(self,job: str,kind: str,body: dict) -> dict:
        if self.runner.current:raise ServiceError('busy','Wait until the running video stops before editing it.',409)
        from guideforge.editing import edit_job
        return edit_job(self,job,kind,body)
    def scene(self,job: str,scene: str,action: str,body: dict) -> dict:
        from guideforge.editing import scene_action
        return scene_action(self,job,scene,action,body)
    def go_draft(self) -> dict:
        from guideforge.bot import drafts
        from guideforge.draft_inputs import draft_inputs,carry_draft_media
        db=self.db()
        try:
            draft=drafts.get_draft(db)
            if draft is None:raise ServiceError('draft','Start a draft with /new first.')
            inputs=draft_inputs(db);body={'source':draft['source'] or None,'notes':draft['notes'],'style':draft['style'] or None,'overrides':inputs['overrides']}
            if draft['script']:body['script']=draft['script']
            if draft['model_override']:body['model']=draft['model_override']
            uploads=inputs.get('uploads',[])
            body.update(file_id=next((r['id'] for r in uploads if r['purpose']=='video'),None),script_file_id=next((r['id'] for r in uploads if r['purpose']=='script'),None),frame_count=inputs.get('frame_count'),draft_media=True)
            value=self.create_job(body);drafts.drop(db);return value
        finally:db.close()
    def make_source(self,value: str,notes: str = '') -> dict:
        idea=None
        if value.isdigit():
            db=self.db()
            try:row=db.execute('SELECT * FROM ideas WHERE id=?',(int(value),)).fetchone()
            finally:db.close()
            if row is None:raise ServiceError('idea','No idea with that number.')
            idea=row['id'];value=row['url'];notes='\n'.join(filter(None,[row['note'],notes]))
        return self.create_job({'source':value,'notes':notes,'idea_id':idea})
    def redo_feedback(self,job: str,text: str,source: str = 'cli') -> dict:
        from guideforge.redo import apply_feedback
        if (self.job_dir(job)/'owner_edits.json').exists() and any(word in text.lower() for word in ('title','caption','packaging','description','hashtag')):raise ServiceError('owner_edits_conflict','Saved posting edits exist. Confirm their replacement in the dashboard before redoing packaging.',409)
        return apply_feedback(job,text,source,through='packaging',config=self.config,root=self.root)
    def publish_now(self,job: str,targets: list[dict],confirm_text: str = '') -> str:
        if any(t.get('mode')=='api_public' for t in targets) and (confirm_text!='YES' or not self.config.publish.allow_public):raise ServiceError('public_confirmation','Public posting requires YES and public publishing enabled.',403)
        if self.dry_run and any(t.get('mode')!='export' for t in targets):raise ServiceError('dry_run','Dry-run jobs export only.',403)
        from guideforge.publishing import publish_job
        with scope(self.config,self.root,job):return publish_job(job,targets,config=self.config,root=self.root)


def for_bot(ctx: Any) -> AppService:
    """Bind the same plain service to an offline or live Telegram context."""
    if ctx.service is None:
        ctx.service=AppService(ctx.config,ctx.root,dry_run=ctx.dry_run)
        if ctx.runner:ctx.service.runner=ctx.runner
        ctx.service.messenger=ctx.messenger
    return ctx.service
