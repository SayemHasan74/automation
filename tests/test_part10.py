"""Offline final-product contracts; HTTP is mocked and all real accounts stay untouched."""
from __future__ import annotations
import json
import logging
import re
import shutil
from contextlib import closing
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import pytest
import responses
from guideforge.config import load_config
from guideforge.core.jobs import create_job,approve_job
from guideforge.core.pipeline import run_job,current_result,stage_input_hash,result_token
from guideforge.core.registry import get_stages
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import set_status
from guideforge.errors import ApprovalRequired,GuideForgeError,QuotaExceeded
from guideforge.fixtures import packaging
from guideforge.packaging_checks import check_packages,postprocess
from guideforge.providers.base import Candidate,PostPackage
from guideforge.publishing import validate_targets,publish_job
from guideforge.bot.handlers import BotContext,handle_text,handle_callback,handle_upload,review_job,database
from guideforge.bot.messenger import FakeMessenger
from guideforge.bot.runner import JobRunner
from guideforge.bot.scheduler import due,daily_run
from guideforge.bot.formatting import split_text
from guideforge.discovery import rank,edit_sources,sources,discover
from guideforge.job_runtime import open_job


def ready(workspace: Any) -> tuple[Path,Any,str]:
    root,cfg=workspace;job=create_job('https://www.instagram.com/reel/PART10/',root=root,config=cfg);assert run_job(job,root=root,config=cfg)=='awaiting_review';return root,cfg,job


def test_migration_config_and_export(workspace: Any) -> None:
    root,cfg,job=ready(workspace)
    with closing(connect(root/'data/guideforge.db')) as db:
        migrate(db);migrate(db);assert db.execute('SELECT count(*) FROM schema_migrations').fetchone()[0]==4
        assert {r['name'] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} >= {'drafts','approvals','schedule_runs'}
    approve_job(job,root=root,config=cfg);assert run_job(job,root=root,config=cfg)=='published'
    for platform in cfg.platforms.enabled:
        folder=root/'data/exports'/job/platform
        assert all((folder/name).is_file() for name in ['final.mp4','cover.jpg','post.json','post.txt'])
    with open_job(job,root=root,config=cfg) as ctx:
        assert ctx.db.execute("SELECT COUNT(*) FROM posts WHERE status='ok'").fetchone()[0]==4
        assert len(json.loads(ctx.db.execute('SELECT targets_json FROM approvals').fetchone()[0]))==4


def test_packaging_rules(workspace: Any) -> None:
    from guideforge.config import get_platform_specs
    root,cfg=workspace;specs=get_platform_specs(root);hook='Check this route first.';raw=packaging(hook,cfg.platforms.enabled)
    raw['packages'][0]['hook']='Invented';raw['packages'][0]['caption']='Wrong opening\nBody';raw['packages'][0]['hashtags']+=['#bad tag','#x']
    fixed,errors,warnings=check_packages(raw,hook,cfg.platforms.enabled,specs);assert not errors and len(warnings)==2
    assert fixed['packages'][0]['caption'].splitlines()[0]==hook and fixed['packages'][0]['hashtags']==['#GTA','#GTAGuide']
    result=postprocess(fixed,cfg,specs,source_url='https://example.com/reel/1')
    assert all(p['hook']==hook for p in result['packages'])
    assert result['packages'][0]['description'].endswith(cfg.packaging.disclosure_line) and 'Idea inspired by:' in result['packages'][0]['description']
    assert result['packages'][2]['caption'].endswith(cfg.packaging.disclosure_line) and 'example.com' not in result['packages'][2]['caption']
    owner=postprocess(fixed,cfg,specs,source_url='https://example.com',owner_script=True);assert 'Idea inspired' not in owner['packages'][0]['description']
    for mutation in [lambda d:d['packages'].pop(),lambda d:d['packages'][0].update(title='x'*101),lambda d:d['packages'][0].update(keywords=['x'*501]),lambda d:d['packages'][1].update(caption=hook+'\nhttps://example.com'),lambda d:d['packages'][2].update(caption=hook+'\n'+'x'*2300),lambda d:d['packages'][3].update(hashtags=['#GTA']*7)]:
        data=packaging(hook,cfg.platforms.enabled);mutation(data);assert check_packages(data,hook,cfg.platforms.enabled,specs)[1]
    small={k:dict(v) for k,v in specs.items()};small['instagram']['caption_max']=100;data=packaging(hook,cfg.platforms.enabled);data['packages'][2]['caption']=hook+'\n'+'x'*70
    assert len(postprocess(data,cfg,small)['packages'][2]['caption'])<=100


def test_approval_modes_and_hash(workspace: Any) -> None:
    root,cfg,job=ready(workspace)
    with pytest.raises(ApprovalRequired):approve_job(job,[{'platform':'instagram','mode':'api_public'}],root=root,config=cfg)
    for platform,mode in [('youtube','api_draft'),('facebook','api_private'),('instagram','api_draft'),('tiktok','api_public')]:
        cfg.publish.allow_public=True
        with pytest.raises(ApprovalRequired):validate_targets([{'platform':platform,'mode':mode}],cfg)
    with open_job(job,root=root,config=cfg) as ctx:
        stage=get_stages()[10];tokens={}
        for s in get_stages()[:10]:
            found=current_result(ctx.db,job,s,ctx.job_dir)
            if found:tokens[s.name]=result_token(*found)
        before=stage_input_hash(stage,ctx,tokens);path=ctx.job_dir/'redo/packaging.txt';path.parent.mkdir();path.write_text('Shorter title',encoding='utf-8');assert stage_input_hash(stage,ctx,tokens)!=before


def test_publish_failure_isolation_and_quota(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.stages.s13_publish as module
    root,cfg,job=ready(workspace);cfg.publish.allow_public=True
    # A non-fake TTS config marks this as a real publishing run, without running TTS.
    with closing(connect(root/'data/guideforge.db')) as db:
        snap=json.loads(db.execute('SELECT config_snapshot_json FROM jobs WHERE id=?',(job,)).fetchone()[0]);snap['providers']['tts']='edge_tts'
        with db:db.execute('UPDATE jobs SET config_snapshot_json=? WHERE id=?',(json.dumps(snap),job))
    original=module.get_provider;calls=[]
    class Failed:
        def publish(self,*args: Any) -> Any:calls.append('youtube');raise GuideForgeError('Test upload failed')
    monkeypatch.setattr(module,'get_provider',lambda kind,name,**kwargs:Failed() if name=='youtube' else original(kind,name,**kwargs))
    assert publish_job(job,[{'platform':'youtube','mode':'api_private'},{'platform':'facebook','mode':'export'}],root=root,config=cfg)=='published'
    with closing(connect(root/'data/guideforge.db')) as db:assert [tuple(r) for r in db.execute('SELECT platform,status FROM posts ORDER BY platform')]==[('facebook','ok'),('youtube','failed')]
    cfg.limits.max_uploads_per_day=0
    # Current quota policy is part of the job snapshot, so set a fresh job's cap below.
    root2,cfg2=workspace;cfg2.limits.max_uploads_per_day=0
    from guideforge.core.quota import Quota
    with closing(connect(root/'data/guideforge.db')) as db:
        with pytest.raises(QuotaExceeded):Quota(db,cfg2).check_and_increment('upload')


def test_discovery_scoring_dedupe_sources(workspace: Any) -> None:
    root,cfg=workspace;db=connect(root/'data/guideforge.db');migrate(db);instant=datetime(2026,12,10,12,tzinfo=timezone.utc)
    candidates=[Candidate('https://youtu.be/'+identifier,title,0,{'view_count':views,'like_count':100,'upload_date':day,'duration':30}) for identifier,title,views,day in [('GOOD','GTA route tips',1000,'20261210'),('OLD','GTA routes',5000,'20261101'),('BAD','GTA mod menu',99999,'20261210'),('MISS','Different game',5000,'20261210')]]
    try:
        ranked=rank(candidates,cfg,db,now=instant);assert len(ranked)==1 and ranked[0].score==pytest.approx(2*__import__('math').log10(1001)+4)
        with db:db.execute("INSERT INTO ideas(url,url_key,status) VALUES (?,?,?)",(ranked[0].url,'youtube:GOOD','dismissed'))
        assert not rank(candidates,cfg,db,now=instant)
    finally:db.close()
    edit_sources('profiles','add','https://www.youtube.com/@example',root=root);edit_sources('searches','add','GTA route tips',root=root)
    assert len(sources(root)['profiles'])==1;edit_sources('profiles','remove',1,root=root);assert not sources(root)['profiles']


def test_scheduler_timezone_once(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;cfg.schedule.enabled=True
    # 13 UTC is 19:00 in Dhaka.
    assert due(cfg,datetime(2026,12,10,13,tzinfo=timezone.utc))
    assert not due(cfg,datetime(2026,12,10,12,59,tzinfo=timezone.utc))
    assert due(cfg,datetime(2026,12,10,15,tzinfo=timezone.utc)) and not due(cfg,datetime(2026,12,10,17,tzinfo=timezone.utc))
    assert not due(cfg,datetime(2026,12,10,13,tzinfo=timezone.utc),already=True)
    cfg.schedule.weekdays=[0];assert not due(cfg,datetime(2026,12,10,13,tzinfo=timezone.utc));cfg.schedule.weekdays=list(range(7))
    monkeypatch.setattr('guideforge.bot.scheduler.discover',lambda **kwargs:[Candidate('https://youtu.be/DAILY','GTA route',1,{})])
    first=daily_run(cfg,root,instant=datetime(2026,12,10,13,tzinfo=timezone.utc));second=daily_run(cfg,root,instant=datetime(2026,12,10,14,tzinfo=timezone.utc));assert len(first['jobs'])==1 and not second['jobs']


def test_bot_security_ideas_drafts_models_style(workspace: Any) -> None:
    root,cfg=workspace;messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1)
    handle_text(ctx,99,'secret text https://youtu.be/NO');assert not messenger.events and ctx.ignored==1
    handle_text(ctx,1,'https://youtu.be/IDEA notes here');handle_text(ctx,1,'https://youtu.be/IDEA')
    assert any('Already saved' in event.get('text','') for event in messenger.events)
    handle_text(ctx,1,'/make 1 extra notes')
    with database(ctx) as db:job=db.execute('SELECT id FROM jobs').fetchone()[0]
    assert 'extra notes' in (root/'data/jobs'/job/'notes.txt').read_text(encoding='utf-8')
    for text in ['/new','/notes Keep the wording','/script Check the route. Move carefully.','/style default','/jobmodel any-future-model','/draft','/go','/models','/models set feedback user-typed-name','/models choices','/style','/style default default','/sources','/search add GTA guide','/schedule time 19:00','/limits','/status','/queue','/help']:
        handle_text(ctx,1,text)
    with database(ctx) as db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0]==2 and not db.execute('SELECT 1 FROM drafts').fetchone()
    assert json.loads((root/'config/local.json').read_text(encoding='utf-8'))['llm']['models']['feedback']=='user-typed-name'


def test_bot_review_approve_second_confirmation(workspace: Any,monkeypatch: Any) -> None:
    root,cfg,job=ready(workspace);messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1)
    review_job(ctx,job);assert any(e['kind']=='video' for e in messenger.events) and any('YouTube title' in e.get('text','') for e in messenger.events)
    handle_callback(ctx,1,'texts:'+job);assert any(e.get('code') for e in messenger.events)
    cfg.publish.allow_public=True;cfg.publish.modes.instagram='api_public';handle_callback(ctx,1,'approve:'+job);handle_callback(ctx,1,'confirm:'+job)
    assert ctx.pending_public and 'Type YES' in messenger.events[-1]['text']
    calls=[];monkeypatch.setattr('guideforge.bot.handlers.publish',lambda *args:calls.append(args))
    handle_text(ctx,1,'NO');assert not calls
    handle_callback(ctx,1,'confirm:'+job);handle_text(ctx,1,'YES');assert len(calls)==1


def test_runner_queue_cancel_recover_and_errors(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;one=create_job('https://youtu.be/ONE',root=root,config=cfg);two=create_job('https://youtu.be/TWO',root=root,config=cfg);messenger=FakeMessenger();calls=[]
    from contextlib import nullcontext
    monkeypatch.setattr('guideforge.bot.runner.keep_awake',lambda:nullcontext())
    def execute(job: str,**kwargs: Any) -> str:
        calls.append(job);kwargs['progress'](5,'script')
        with closing(connect(root/'data/guideforge.db')) as db:set_status(db,job,'awaiting_review')
        return 'awaiting_review'
    runner=JobRunner(cfg,root,messenger,lambda job:calls.append('review:'+job),execute=execute);runner.run_once();assert calls[0]==one
    runner.cancel(two)
    with closing(connect(root/'data/guideforge.db')) as db:
        set_status(db,two,'running')
    runner.recover()
    with closing(connect(root/'data/guideforge.db')) as db:assert db.execute('SELECT status FROM jobs WHERE id=?',(two,)).fetchone()[0]=='queued';set_status(db,two,'running')
    runner.recover()
    with closing(connect(root/'data/guideforge.db')) as db:assert db.execute('SELECT status FROM jobs WHERE id=?',(two,)).fetchone()[0]=='failed'
    runner.retry(two);runner.execute=lambda *a,**k:(_ for _ in ()).throw(GuideForgeError('fail'));runner.run_once();assert 'Retry' in str(messenger.events[-1])


def test_upload_assets_long_text_and_update_refusal(workspace: Any) -> None:
    root,cfg=workspace;messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1,runner=SimpleNamespace(current='job',step='render'))
    handle_text(ctx,1,'/update');assert 'running' in messenger.events[-1]['text']
    assert all(len(chunk.encode('utf-16-le'))//2<4000 for chunk in split_text('🚗'*8000))
    wrong=root/'bad.exe';wrong.write_bytes(b'not audio');handle_upload(ctx,1,wrong,'/musicadd calm');assert 'mp3' in messenger.events[-1]['text']
    big=root/'big.mp4'
    with big.open('wb') as stream:stream.truncate(21*1024*1024)
    handle_upload(ctx,1,big);assert 'too large' in messenger.events[-1]['text']
    script=root/'owner.txt';script.write_text('Check the route.',encoding='utf-8');handle_text(ctx,1,'/new');handle_upload(ctx,1,script,'/script')
    with database(ctx) as db:assert db.execute('SELECT script FROM drafts').fetchone()[0]=='Check the route.'


@responses.activate
def test_facebook_instagram_http(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.providers.publish.facebook import FacebookPublisher
    from guideforge.providers.publish.instagram import InstagramPublisher
    root,cfg=workspace;video=root/'v.mp4';video.write_bytes(b'video');package=PostPackage(**packaging('Hook here',['facebook'])['packages'][0])
    monkeypatch.setenv('FACEBOOK_PAGE_ID','page');monkeypatch.setenv('FACEBOOK_PAGE_TOKEN','test-secret')
    base='https://graph.facebook.com/v27.0';responses.post(base+'/page/video_reels',json={'video_id':'vid','upload_url':'https://rupload.facebook.com/video-upload/vid'});responses.post('https://rupload.facebook.com/video-upload/vid',json={'success':True});responses.get(base+'/vid',json={'status':{'video_status':'ready'}});responses.post(base+'/page/video_reels',json={'success':True})
    result=FacebookPublisher().publish(package,video,None,'api_draft');assert result.external_id=='vid';assert responses.calls[1].request.headers['offset']=='0';assert 'DRAFT' in responses.calls[3].request.body
    monkeypatch.setenv('INSTAGRAM_USER_ID','ig');monkeypatch.setenv('INSTAGRAM_ACCESS_TOKEN','test-secret');base='https://graph.instagram.com/v27.0'
    responses.post(base+'/ig/media',json={'id':'container','uri':'https://rupload.facebook.com/ig-api-upload/container'});responses.post('https://rupload.facebook.com/ig-api-upload/container',json={'success':True});responses.get(base+'/container',json={'status_code':'FINISHED'});responses.post(base+'/ig/media_publish',json={'id':'published'})
    assert InstagramPublisher().publish(package,video,None,'api_public').external_id=='published'
    with pytest.raises(GuideForgeError):InstagramPublisher().publish(package,video,None,'api_draft')


@responses.activate
def test_tiktok_http(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.auth import save_token,token_path
    from guideforge.providers.publish.tiktok import TikTokPublisher,chunks
    import time
    root,cfg=workspace;save_token(token_path('tiktok',cfg,root),{'access_token':'test-secret','expires_at':time.time()+3600});video=root/'v.mp4';video.write_bytes(b'video');package=PostPackage(**packaging('Hook here',['tiktok'])['packages'][0])
    responses.post('https://open.tiktokapis.com/v2/post/publish/inbox/video/init/',json={'data':{'publish_id':'draft','upload_url':'https://open-upload.tiktokapis.com/video/'},'error':{'code':'ok'}});responses.put('https://open-upload.tiktokapis.com/video/',status=201)
    result=TikTokPublisher(config=cfg,root=root).publish(package,video,None,'api_draft');assert 'inbox' in result.notes;assert responses.calls[1].request.headers['Content-Range']=='bytes 0-4/5'
    assert chunks(70*1024*1024)==(32*1024*1024,2)


def test_youtube_privacy_mapping(workspace: Any) -> None:
    from guideforge.providers.publish.youtube import YouTubePublisher
    root,cfg=workspace;video=root/'v.mp4';video.write_bytes(b'video');package=PostPackage(**packaging('Hook here',['youtube'])['packages'][0]);calls=[]
    class Upload:
        def next_chunk(self,**kwargs: Any) -> tuple:return None,{'id':'id','status':{'privacyStatus':'private'}}
    class Service:
        def videos(self) -> Any:return self
        def insert(self,**kwargs: Any) -> Any:calls.append(kwargs);return Upload()
    result=YouTubePublisher(config=cfg,root=root,service=Service()).publish(package,video,None,'api_public');assert 'forces private' in result.notes or 'force private' in result.notes
    assert calls[0]['body']['status']['privacyStatus']=='public' and calls[0]['body']['status']['containsSyntheticMedia']
    assert calls[0]['media_body'].chunksize()==8*1024*1024


def test_backup_retention_and_platform_commands(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.operations import backup
    from guideforge import platform_utils as platform
    root,cfg=workspace;folder=root/'data/backups';folder.mkdir(parents=True)
    for day in range(1,10):(folder/f'202001{day:02}').mkdir()
    output=backup(cfg,root);assert (output/'guideforge.db').is_file() and len(list(folder.iterdir()))==7
    monkeypatch.setattr(platform,'is_windows',lambda:True);assert platform.detached_options()['creationflags']==520;assert platform.restart_command(root)[0].endswith('python.exe')
    monkeypatch.setattr(platform,'is_windows',lambda:False);monkeypatch.setattr(platform,'is_macos',lambda:True);monkeypatch.setattr(shutil,'which',lambda name:'/fake/'+name)
    assert platform.awake_command(123)==['/fake/caffeinate','-i','-w','123'] and platform.detached_options()=={'start_new_session':True}


@responses.activate
def test_youtube_google_endpoint_upload(workspace: Any,monkeypatch: Any) -> None:
    from googleapiclient.discovery import build_from_document
    from googleapiclient.discovery_cache import get_static_doc
    import httplib2
    import requests
    from guideforge.providers.publish.youtube import YouTubePublisher
    root,cfg=workspace;video=root/'video.mp4';video.write_bytes(b'mock-video');package=PostPackage(**packaging('Hook here',['youtube'])['packages'][0])
    from guideforge.providers.publish.youtube import RequestsHttp
    monkeypatch.setattr('google.auth.transport.requests.AuthorizedSession',lambda credentials:requests.Session())
    service=build_from_document(get_static_doc('youtube','v3'),http=RequestsHttp(None))
    responses.post(re.compile(r'https://(?:www|youtube)\.googleapis\.com/upload/youtube/v3/videos.*'),status=200,headers={'Location':'https://uploads.example.test/session'})
    responses.put('https://uploads.example.test/session',json={'id':'mock-id','status':{'privacyStatus':'private'}})
    result=YouTubePublisher(config=cfg,root=root,service=service).publish(package,video,None,'api_public')
    assert result.external_id=='mock-id' and 'PRIVATE' in result.notes
    assert json.loads(responses.calls[0].request.body)['status']['privacyStatus']=='public'


@responses.activate
def test_http_transient_permanent_and_poll_errors(monkeypatch: Any,caplog: Any) -> None:
    from guideforge.providers.publish.http import request,poll,upload_url
    monkeypatch.setattr('guideforge.providers.publish.http.time.sleep',lambda seconds:None)
    url='https://example.test/upload';responses.get(url,status=503);responses.get(url,json={'ok':True})
    assert request('GET',url)['ok'] and len(responses.calls)==2
    responses.get(url,status=403,json={'error':{'code':190,'message':'not logged'}})
    with pytest.raises(GuideForgeError):request('GET',url)
    assert len(responses.calls)==3
    with pytest.raises(GuideForgeError):poll(lambda:{'status':'ERROR'},lambda v:False,lambda v:True)
    with pytest.raises(GuideForgeError):upload_url('https://evil.test/upload',('facebook.com',))
    assert 'not logged' not in caplog.text


def test_discovery_model_fallback(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.discovery as module
    root,cfg=workspace;cfg.llm.provider='stub';cfg.discovery.use_llm_pick=True
    class Discovery:
        def find(self,limit: int) -> list:return [Candidate('https://youtu.be/PICK','GTA guide',0,{'view_count':100})]
    class Broken:
        def complete(self,*args: Any,**kwargs: Any) -> Any:raise GuideForgeError('Model unavailable')
    monkeypatch.setattr(module,'get_provider',lambda kind,name,**kwargs:Discovery() if kind=='discovery' else Broken())
    assert discover(config=cfg,root=root)[0].title=='GTA guide'


def test_packaging_repair_uses_finished_images(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.providers.base import LLMResult
    root,cfg,job=ready(workspace);stages=get_stages();calls=[]
    # Replace just this stage's context completion; no external Codex process.
    stage=stages[10];original=stage.run
    def run(ctx: Any) -> Any:
        ctx.config.llm.provider='stub';qc=ctx.stage_dir('qc');(qc/'sheet.jpg').write_bytes(b'image');(qc/'cover.jpg').write_bytes(b'image');ctx.results['qc'].files.update(sheet='sheet.jpg',cover_1='cover.jpg')
        def complete(task: str,prompt: str,**options: Any) -> Any:
            calls.append(options);data=packaging(ctx.previous('script').data['hook'],ctx.config.platforms.enabled)
            if len(calls)==1:data['packages'][0]['title']='x'*101
            return LLMResult('',data,'stub',{})
        ctx.complete=complete;return original(ctx)
    stage.run=run
    run_job(job,from_stage='packaging',up_to='packaging',stages=stages,force_stages={'packaging'},root=root,config=cfg)
    assert len(calls)==2 and all(len(call['images'])==2 for call in calls)


def test_packaging_redo_returns_to_review(workspace: Any) -> None:
    from guideforge.redo import redo_job
    root,cfg,job=ready(workspace)
    result=redo_job(job,'packaging',feedback='Use a clearer title',root=root,config=cfg)
    assert result['versions_created']==['packaging v2'] and not result['error']
    with open_job(job,root=root,config=cfg) as ctx:assert (ctx.job_dir/'redo/packaging.txt').read_text(encoding='utf-8').strip()=='Use a clearer title'


def test_bot_remaining_plain_commands_and_buttons(workspace: Any,monkeypatch: Any) -> None:
    root,cfg,job=ready(workspace);messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1)
    from guideforge.settings import set_local
    from guideforge.bot import handlers as module
    for command in ['/start','/ideas','/draft','/new','/dropdraft','/cancelredo','/version','/source add https://www.youtube.com/@test','/source remove 1','/search add GTA guide','/search remove 1','/schedule','/schedule on','/schedule off','/bg','/bg set none','/assets','/versions '+job,'/use '+job+' script 1','/pause','/resume','/stop']:
        handle_text(ctx,1,command)
    from guideforge.versions import unpin
    unpin(job,'script',root=root,config=cfg)
    handle_callback(ctx,1,'details:'+job);handle_callback(ctx,1,'versions:'+job)
    handle_callback(ctx,1,'rule:missing');assert 'did not work' in messenger.events[-1]['text']
    handle_text(ctx,1,'https://youtu.be/NEWIDEA note');handle_callback(ctx,1,'dismiss:1')
    handle_text(ctx,1,'/new');handle_text(ctx,1,'https://youtu.be/DRAFTSOURCE');handle_text(ctx,1,'/draft');handle_text(ctx,1,'/dropdraft')
    monkeypatch.setattr(module,'preview',lambda context,arg:context.messenger.send_text('preview '+arg));handle_text(ctx,1,'/preview '+job)
    monkeypatch.setattr('guideforge.stylefrom.stylefrom',lambda *a,**k:root/'style/profiles/mock');handle_text(ctx,1,'/stylefrom https://youtu.be/STYLE')
    monkeypatch.setattr('guideforge.discovery.discover',lambda **kwargs:[]);handle_text(ctx,1,'/discover')
    handle_callback(ctx,1,'redo:'+job);handle_text(ctx,1,'/cancelredo');assert ctx.pending_redo is None
    assert any('No new matching' in e.get('text','') for e in messenger.events)


def test_restart_self_delegates_safe_arguments(workspace: Any,monkeypatch: Any) -> None:
    from guideforge import platform_utils as platform
    root,cfg=workspace;calls=[]
    monkeypatch.setattr('guideforge.subprocess_utils.launch_detached',lambda args,**kwargs:calls.append((args,kwargs)))
    def exit_process() -> None:raise SystemExit(0)
    monkeypatch.setattr(platform,'exit_process',exit_process)
    with pytest.raises(SystemExit):platform.restart_self(root)
    assert calls[0][0][-1]=='bot' and isinstance(calls[0][0],list) and 'shell' not in calls[0][1]


def test_windows_keep_awake_is_cleared(monkeypatch: Any) -> None:
    import ctypes
    from guideforge import platform_utils as platform
    calls=[];monkeypatch.setattr(platform,'is_windows',lambda:True);monkeypatch.setattr(platform,'is_macos',lambda:False)
    monkeypatch.setattr(ctypes,'windll',SimpleNamespace(kernel32=SimpleNamespace(SetThreadExecutionState=lambda value:calls.append(value))),raising=False)
    with pytest.raises(RuntimeError):
        with platform.keep_awake():raise RuntimeError('Interrupted')
    assert calls==[0x80000001,0x80000000]


def test_duplicate_post_guard_and_dry_public_safety(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.stages.s13_publish as publish
    root,cfg,job=ready(workspace);approve_job(job,root=root,config=cfg);run_job(job,root=root,config=cfg)
    with open_job(job,root=root,config=cfg) as runtime:
        runtime.config.publish.allow_public=True;runtime.dry_run=False;runtime.directories['publish']=runtime.job_dir/'13_publish/v2';runtime.stage_dir('publish').mkdir()
        with runtime.db:
            runtime.db.execute('UPDATE approvals SET targets_json=? WHERE job_id=?',(json.dumps([{'platform':'youtube','mode':'api_private'}]),job));runtime.db.execute("UPDATE jobs SET status='publishing' WHERE id=?",(job,))
        def forbidden(*a: Any,**k: Any) -> Any:raise AssertionError('duplicate upload must not call provider')
        monkeypatch.setattr(publish,'get_provider',forbidden)
        result=get_stages()[12].run(runtime);assert result.data['posts'][0]['skipped'] and result.data['success_count']==1
    # A dry pipeline converts even pre-existing public approvals to local export.
    with closing(connect(root/'data/guideforge.db')) as db:
        with db:db.execute('UPDATE approvals SET targets_json=? WHERE job_id=?',(json.dumps([{'platform':'youtube','mode':'api_public'}]),job));db.execute("UPDATE jobs SET status='approved' WHERE id=?",(job,))
    from guideforge.providers.publish.export import ExportPublisher
    monkeypatch.setattr(publish,'get_provider',lambda kind,name,**kwargs:ExportPublisher(kwargs['export_dir']) if name=='export' else forbidden())
    assert run_job(job,from_stage='publish',only_stage='publish',root=root,config=cfg,dry_run=True,force_stages={'publish'})=='published'


@responses.activate
def test_token_refresh_and_no_token_logging(workspace: Any,monkeypatch: Any,caplog: Any) -> None:
    from guideforge.auth import save_token,token_path,tiktok_token,auth_status
    from guideforge.providers.publish.http import request
    root,cfg=workspace;monkeypatch.setenv('TIKTOK_CLIENT_KEY','dummy-key');monkeypatch.setenv('TIKTOK_CLIENT_SECRET','dummy-secret');save_token(token_path('tiktok',cfg,root),{'access_token':'old','refresh_token':'dummy-refresh','expires_at':0})
    responses.post('https://open.tiktokapis.com/v2/oauth/token/',json={'access_token':'new-dummy-token','refresh_token':'next-dummy-refresh','expires_in':3600})
    assert tiktok_token(cfg,root)['access_token']=='new-dummy-token'
    assert 'new-dummy-token' not in caplog.text and 'dummy-secret' not in caplog.text
    assert auth_status(cfg,root)['tiktok']=='token valid'


def test_valid_assets_and_more_bot_callbacks(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.assets import add_music,add_sfx,add_font
    from guideforge.bot import handlers as module
    from PIL import Image
    root,cfg=workspace;messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1)
    audio=root/'audio.wav';audio.write_bytes(b'fixture audio');assert add_music(audio,'calm',root=root).is_file();assert add_sfx(audio,'whoosh',root=root).is_file()
    image=root/'bg.jpg';Image.new('RGB',(8,8),'navy').save(image);handle_upload(ctx,1,image,'/bgadd sky');assert (root/'assets/backgrounds/sky.jpg').exists()
    handle_callback(ctx,1,'bg:sky.jpg');cfg.llm.model_choices=['free-text model'];handle_callback(ctx,1,'model:0')
    handle_text(ctx,1,'/font heading default');handle_text(ctx,1,'/assets');assert 'Missing SFX' in messenger.events[-1]['text']
    audio2=root/'ding.wav';audio2.write_bytes(b'fixture');handle_upload(ctx,1,audio2,'/sfxadd ding');handle_upload(ctx,1,audio2,'/musicadd energetic')
    default=root/'assets/fonts/default_heading.woff';copy=root/'font.woff';shutil.copyfile(default,copy);handle_upload(ctx,1,copy,'/fontadd extra.woff');assert (root/'assets/fonts/extra.woff').exists()
    handle_text(ctx,1,'/new');video=root/'clip.mp4';video.write_bytes(b'fixture video');handle_upload(ctx,1,video)
    with database(ctx) as db:assert db.execute('SELECT source_kind FROM drafts').fetchone()[0]=='file'
    ctx.rules['one']='Keep narration clear.';handle_callback(ctx,1,'rule:one')
    monkeypatch.setattr(module,'perform_update',lambda c:c.messenger.send_text('updated'));handle_callback(ctx,1,'update:confirm');assert messenger.events[-1]['text']=='updated'


def test_queue_creation_while_pipeline_lock_held(workspace: Any) -> None:
    from guideforge.locking import pipeline_lock
    root,cfg=workspace
    from guideforge.paths import ensure_data
    with pipeline_lock(ensure_data(cfg,root)):
        job=create_job('https://youtu.be/QUEUEWHILEBUSY',notes='Preserve these notes',root=root,config=cfg)
    assert (root/'data/jobs'/job/'notes.txt').read_text(encoding='utf-8')=='Preserve these notes'


def test_update_guards_and_script_gateway(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.operations as operations
    root,cfg=workspace;calls=[]
    monkeypatch.setattr(operations,'git_status',lambda *a,**k:{'available':True,'remote':True,'dirty':False})
    monkeypatch.setattr(operations,'run_command',lambda args,**kwargs:(calls.append((args,kwargs)) or SimpleNamespace(stdout='last five commit subjects')))
    assert 'completed' in operations.update(cfg,root) and calls[0][1]['timeout']==3600 and isinstance(calls[0][0],list)
    monkeypatch.setattr(operations,'git_status',lambda *a,**k:{'available':True,'remote':True,'dirty':True})
    with pytest.raises(GuideForgeError,match='local changes'):operations.update(cfg,root)
    job=create_job('https://youtu.be/BUSYUPDATE',root=root,config=cfg)
    with closing(connect(root/'data/guideforge.db')) as db:set_status(db,job,'running')
    with pytest.raises(GuideForgeError,match='running'):operations.update(cfg,root)
