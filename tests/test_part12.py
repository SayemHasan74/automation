"""Offline activity, service and HTTP contract tests."""
import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any
import pytest
from fastapi.testclient import TestClient
from guideforge.activity import emit,events,scope,heartbeat
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.service import AppService
from guideforge.server.app import create_app
from guideforge.terminal import write,lines,strip_ansi

@pytest.fixture
def service(workspace: Any,monkeypatch: Any) -> Any:
    monkeypatch.setenv('DASHBOARD_TOKEN','')
    monkeypatch.setattr('guideforge.operations.git_status',lambda *a,**kw:{'available':True,'commit':'fixture','updates':0})
    root,cfg=workspace;cfg.activity.progress_min_interval_ms=0
    return AppService(cfg,root,dry_run=True)

@pytest.fixture
def client(service: Any) -> Any:
    with TestClient(create_app(service),base_url='http://localhost',client=('127.0.0.1',50000)) as c:yield c


def test_emit_catalog_throttle_and_redaction(service: Any,monkeypatch: Any) -> None:
    job=service.create_job({'link':'https://example.test/events'})['id'];monkeypatch.setenv('DASHBOARD_TOKEN','secret-value-123456')
    event=emit(job,'warning',message='token=secret-value-123456',config=service.config,root=service.root)
    assert 'secret-value' not in json.dumps(event)
    service.config.activity.progress_min_interval_ms=500
    for i in (1,1,2):emit(job,'image_progress',key='images',data={'i':i,'n':5},config=service.config,root=service.root)
    rows=service.log_events(job);assert sum(r['key']=='images' for r in rows)==1
    assert rows[-1]['replace'] and 'Generating image 1 of 5'==rows[-1]['message']
    assert len((service.job_dir(job)/'activity.jsonl').read_text(encoding='utf-8').splitlines())==len(rows)
    from guideforge.humanize import render,duration
    assert '{' not in render({'x':'Hello {missing}'},'x',{}) and duration(92)=='1m 32s'


def test_pipeline_events_cache_failure_and_progress(service: Any) -> None:
    job=service.create_job({'link':'https://example.test/lifecycle'})['id'];run_job(job,config=service.config,root=service.root)
    rows=service.log_events(job);kinds=[r['kind'] for r in rows]
    assert kinds.count('stage_started')==12 and kinds.count('stage_finished')+kinds.count('stage_skipped')==12
    assert kinds.index('job_started')<kinds.index('stage_started')<kinds.index('job_finished')
    assert kinds[-1]=='approval_needed' and any(r['kind']=='warning' for r in rows)
    before=rows[-1]['id'];run_job(job,config=service.config,root=service.root)
    assert sum(r['kind']=='stage_cached' for r in service.log_events(job,before))==12
    summary=service.job_summary(job);assert len(summary['pipeline'])==13 and 90<summary['overall_percent']<100
    assert summary['eta_seconds'] is None
    from guideforge.core.stage import Stage
    class Failed(Stage):
        name='bad';order=1;reads=[]
        def run(self,ctx: Any) -> Any:raise ValueError('fixture failure')
    failed=service.create_job({'link':'https://example.test/failed'})['id']
    with pytest.raises(ValueError):run_job(failed,config=service.config,root=service.root,stages=[Failed()])
    assert service.log_events(failed)[-1]['kind']=='job_failed'


def test_terminal_offsets_cap_and_ansi(service: Any,monkeypatch: Any) -> None:
    path=service.data/'logs/test.log';monkeypatch.setenv('DASHBOARD_TOKEN','do-not-show-token')
    write(path,'ffmpeg:err','\x1b[31mfirst\x1b[0m\nAuthorization: Bearer do-not-show-token',config=service.config)
    before=lines(path);assert len(before)==2 and before[0]['id']==0 and '\x1b' in before[0]['line']
    assert 'do-not-show' not in path.read_text(encoding='utf-8');assert not lines(path,before[-1]['id'])
    write(path,'node:out','last',config=service.config);assert len(lines(path,before[-1]['id'],plain=True))==1
    assert '\x1b' not in lines(path,plain=True)[0]['line']
    service.config.dashboard.terminal_max_mb=.00001
    write(path,'node:out','10%',config=service.config,progress=True);size=path.stat().st_size
    write(path,'node:out','20%',config=service.config,progress=True);assert path.stat().st_size==size
    write(path,'node:err','failed',config=service.config,level='error');assert path.stat().st_size>size


def test_heartbeat_and_interrupted(service: Any) -> None:
    service.config.activity.heartbeat_after_sec=.01;job=service.create_job({'link':'https://example.test/heartbeat'})['id']
    with scope(service.config,service.root,job):
        with heartbeat(job,'script','fixture'):time.sleep(.035)
    assert any(r['kind']=='waiting' for r in service.log_events(job))
    from guideforge.progress import interrupted,start,finish,table
    with scope(service.config,service.root,job):start(job,'script',1)
    interrupted(service.config,service.root)
    db=service.db();row=db.execute("SELECT error,status FROM stage_runs WHERE job_id=?",(job,)).fetchone();db.close();assert tuple(row)==('interrupted','failed')


def test_server_groups_and_error_format(client: Any,service: Any) -> None:
    for path in ['/api/state','/api/jobs','/api/config/schema','/api/models','/api/styles','/api/assets','/api/queue','/api/ideas','/api/draft','/api/schedule','/api/sources','/api/searches','/api/mychannels','/api/auth/status','/api/logs/app','/live']:
        result=client.get(path);assert result.status_code==200,(path,result.text)
    assert client.get('/api/jobs/missing').status_code==404
    assert 'error' in client.get('/api/unknown').json()
    assert client.post('/api/jobs',json={}).status_code==400
    schema=client.get('/api/config/schema').json();assert 'dashboard' in schema['schema']['properties']
    assert client.post('/api/queue/pause').json()['paused'];assert not client.post('/api/queue/resume').json()['paused']


def test_host_and_token(service: Any,monkeypatch: Any) -> None:
    service.config.dashboard.host='192.0.2.10';monkeypatch.setenv('DASHBOARD_TOKEN','test-only-token')
    with TestClient(create_app(service),base_url='http://192.0.2.10') as c:
        assert c.get('/api/queue').status_code==401
        assert c.get('/api/queue',headers={'Authorization':'Bearer test-only-token'}).status_code==200
        assert c.get('/api/queue',headers={'Host':'evil.example'}).status_code==403
        assert c.get('/api/queue',headers={'Authorization':'Bearer test-only-token','Origin':'https://evil.example'}).status_code==403
    from guideforge.server.security import check_token
    assert check_token('Bearer test-only-token','test-only-token')


def test_upload_paths_range_open(client: Any,service: Any,monkeypatch: Any) -> None:
    result=client.post('/api/uploads?purpose=script',files={'file':('notes.txt',b'owner instructions','text/plain')});assert result.status_code==200
    assert client.post('/api/uploads?purpose=image',files={'file':('bad.exe',b'bad')}).status_code==415
    service.config.dashboard.max_upload_mb=.000001
    assert client.post('/api/uploads?purpose=script',files={'file':('big.txt',b'too large')}).status_code==413
    job=service.create_job({'link':'https://example.test/file-boundary'})['id'];folder=service.job_dir(job);(folder/'sample.mp4').write_bytes(bytes(range(100)))
    response=client.get(f'/api/jobs/{job}/files/sample.mp4',headers={'Range':'bytes=10-19'});assert response.status_code==206 and response.content==bytes(range(10,20))
    assert client.get(f'/api/jobs/{job}/files/%2e%2e%2fguideforge.db').status_code==403
    (folder/'.env').write_text('private',encoding='utf-8');assert client.get(f'/api/jobs/{job}/files/.env').status_code==403
    from guideforge.server.security import safe_path,ServiceError
    with pytest.raises(ServiceError):safe_path(folder,'../escape')
    with pytest.raises(ServiceError):safe_path(folder,'Z:escape')
    opened=[];monkeypatch.setattr('guideforge.platform_utils.open_folder',lambda p:opened.append(p))
    assert client.post('/api/open',json={'kind':'job','id':job}).json()['opened'] and opened==[folder]
    assert not service.open_folder({'kind':'job','id':job},'192.0.2.11')['opened']


def test_settings_prompts_and_style_history(client: Any,service: Any) -> None:
    assert client.put('/api/settings',json={'not_a_setting':True}).status_code==400
    assert client.put('/api/settings',json={'publish':{'allow_public':True}}).status_code==403
    assert client.put('/api/settings',json={'publish':{'allow_public':True},'confirm_text':'YES'}).status_code==200
    assert client.put('/api/settings',json={'limits':{'max_videos_per_day':9}}).json()['values']['limits']['max_videos_per_day']==9
    prompt=client.get('/api/prompts/script').json()['content']
    assert client.put('/api/prompts/script',json={'content':prompt+' {{unknown}}'}).status_code==400
    assert client.put('/api/prompts/script',json={'content':prompt+'\nA harmless comment.'}).status_code==200
    assert list((service.root/'prompts/.history').glob('*'))
    assert client.put('/api/styles/default/files/topic.json',json={'content':'{"video_kind": 4}'}).status_code==400
    assert client.put('/api/styles/default/files/topic.json',json={'content':'{"video_kind":"GTA guide"}'}).status_code==200
    assert list((service.root/'style/.history').glob('*'))


def test_approve_public_gate(client: Any,service: Any) -> None:
    job=service.create_job({'link':'https://example.test/approval'})['id'];run_job(job,config=service.config,root=service.root)
    targets=[{'platform':'youtube','mode':'api_public'}]
    assert client.post(f'/api/jobs/{job}/approve',json={'targets':targets}).status_code==403
    assert client.post(f'/api/jobs/{job}/approve',json={'targets':targets,'confirm_text':'YES'}).status_code==403


def test_owner_package_edit_no_llm_and_conflict(client: Any,service: Any) -> None:
    job=service.create_job({'link':'https://example.test/owner-edit'})['id'];run_job(job,config=service.config,root=service.root)
    result=client.patch(f'/api/jobs/{job}/packaging',json={'packages':{'youtube':{'title':'Owner-approved title'}}});assert result.status_code==200,result.text
    assert client.get(f'/api/jobs/{job}/stages/packaging').json()['packages'][0]['title']=='Owner-approved title'
    assert client.post(f'/api/jobs/{job}/redo',json={'stage':'packaging','feedback':'better title'}).status_code==409


def test_sse_history_reconnect_and_heartbeat(service: Any) -> None:
    from guideforge.server.sse import stream
    job=service.create_job({'link':'https://example.test/sse'})['id'];rows=service.log_events(job);first=rows[0]['id']
    class Request:
        query_params={};headers={'last-event-id':str(first)}
        async def is_disconnected(self) -> bool:return False
    async def consume() -> list[str]:
        generator=stream(Request(),service,job);value=await anext(generator);await generator.aclose();return [value]
    blocks=asyncio.run(consume());assert 'id: '+str(rows[1]['id']) in blocks[0] and 'id: '+str(first)+'\n' not in blocks[0]


def test_retention(service: Any) -> None:
    from guideforge.cleanup import cleanup
    job=service.create_job({'link':'https://example.test/oldlog'})['id'];db=service.db()
    with db:db.execute("UPDATE jobs SET created_at='2000-01-01T00:00:00+00:00' WHERE id=?",(job,));db.execute("UPDATE events SET ts='2000-01-01T00:00:00+00:00' WHERE job_id=?",(job,))
    cleanup(service.data,db,30,dry_run=False);assert not db.execute('SELECT 1 FROM events WHERE job_id=?',(job,)).fetchone();assert not (service.job_dir(job)/'activity.jsonl').exists();db.close()

@pytest.mark.render_stub
def test_streamed_tools_utf8_and_codex_prompt_secrecy(service: Any,monkeypatch: Any) -> None:
    import os,sys
    monkeypatch.setenv('GUIDEFORGE_STUB_PYTHON',sys.executable)
    from guideforge.subprocess_utils import run_streaming,run_with_timeout_killtree
    from guideforge.paths import repo_root
    from guideforge.platform_utils import is_windows
    node=repo_root()/'tests/fakes'/('node.cmd' if is_windows() else 'node');monkeypatch.setenv('STUB_NODE_RECORD',str(service.data/'node.json'));monkeypatch.setenv('STUB_NODE_STREAM','1')
    job=service.create_job({'link':'https://example.test/stream-tools'})['id']
    with scope(service.config,service.root,job):
        result=run_streaming([str(node),'stream'],10,lambda line:None,cwd=service.root)
    rows=service.terminal(job,plain=True);assert 'concurrent stdout' in result.stdout and 'concurrent stderr' in result.stderr
    assert any('[node:out]' in row['line'] for row in rows) and any('[node:err]' in row['line'] for row in rows)
    assert '\ufffd' in result.stdout
    codex=repo_root()/'tests/fakes'/('codex.cmd' if is_windows() else 'codex');monkeypatch.setenv('STUB_CODEX_RECORD',str(service.data/'codex.jsonl'));monkeypatch.setenv('STUB_CODEX_STDERR','OWNER_PRIVATE_PROMPT\nprogress done')
    with scope(service.config,service.root,job):run_with_timeout_killtree([str(codex),'exec'],'OWNER_PRIVATE_PROMPT',10,service.root,dict(os.environ))
    assert 'OWNER_PRIVATE_PROMPT' not in (service.job_dir(job)/'terminal.log').read_text(encoding='utf-8')


def test_weighted_eta_math(service: Any) -> None:
    from guideforge.progress import start,finish,table
    job=service.create_job({'link':'https://example.test/eta'})['id']
    with scope(service.config,service.root,job):
        start(job,'ingest',1);finish(job,'ingest','done',10,1)
        start(job,'ingest',2)
        from guideforge.activity import progress
        progress(percent=50)
    result=table(job,service.config,service.root);stage=result['pipeline'][0];assert stage['eta_seconds']==5 and result['overall_percent']==pytest.approx(1.5/92*100,abs=.1)


def test_app_lock_and_queued_cli(workspace: Any,monkeypatch: Any) -> None:
    from functools import partial
    from guideforge import cli
    from filelock import FileLock
    root,cfg=workspace;monkeypatch.setattr(cli,'get_config',lambda:cfg);monkeypatch.setattr(cli,'create_job',partial(create_job,root=root));monkeypatch.setattr(cli,'ensure_data',lambda cfg:root/'data')
    (root/'data').mkdir(exist_ok=True)
    with FileLock(root/'data/app.lock'):
        monkeypatch.setattr(cli,'run_job',lambda *a,**k:pytest.fail('Queued creation must not execute'))
        assert cli.main(['make','https://example.test/queued','--dry-run','--queue'])==0


def test_open_folder_argument_lists(service: Any,monkeypatch: Any) -> None:
    import guideforge.platform_utils as platform
    calls=[];monkeypatch.setattr(platform,'is_windows',lambda:False);monkeypatch.setattr(platform,'is_macos',lambda:True);monkeypatch.setattr('shutil.which',lambda name:name)
    monkeypatch.setattr('guideforge.subprocess_utils.run_command',lambda args,**kwargs:calls.append((args,kwargs)))
    platform.open_folder(service.data);assert calls==[(['open',str(service.data)],{'timeout':10})]
    monkeypatch.setattr(platform,'is_macos',lambda:False);assert platform.folder_command(service.data)==['xdg-open',str(service.data)]


def test_remaining_endpoint_groups(client: Any,service: Any) -> None:
    from PIL import Image
    import io
    pic=io.BytesIO();Image.new('RGB',(48,48),'purple').save(pic,format='PNG');raw=pic.getvalue()
    assert client.post('/api/styles',json={'name':'fresh','from':'default'}).status_code==200
    assert client.post('/api/styles/fresh/activate').status_code==200
    assert client.delete('/api/styles/fresh').status_code==409
    assert client.post('/api/styles/default/activate').status_code==200
    assert client.delete('/api/styles/fresh').status_code==200
    assert client.post('/api/assets/backgrounds',files={'file':('owner.png',raw,'image/png')}).status_code==200
    assert client.put('/api/assets/selection',json={'background':'owner.png'}).status_code==200
    assert client.delete('/api/assets/backgrounds/owner.png').status_code==200
    assert client.post('/api/sources',json={'url':'https://example.test/channel','style':'default'}).status_code==200
    assert client.patch('/api/sources/1',json={'style':'auto'}).status_code==200
    assert client.delete('/api/sources/1').status_code==200
    assert client.post('/api/mychannels',json={'url':'https://example.test/own'}).status_code==200
    assert client.patch('/api/mychannels/1',json={'style':'default'}).status_code==200
    assert client.get('/api/mychannels').json()[0]['style']=='default'
    assert client.put('/api/schedule',json={'enabled':False,'time':'18:30'}).status_code==200
    assert client.get('/api/schedule/history').status_code==200
    assert client.put('/api/draft',json={'notes':'Owner draft note'}).json()['notes']=='Owner draft note'
    assert client.post('/api/ideas',json={'link':'https://example.test/idea','note':'note'}).status_code==200
    identity=client.get('/api/ideas').json()[0]['id'];assert client.delete('/api/ideas/'+str(identity)).status_code==200
    assert client.post('/api/discover',json={'limit':2}).status_code==200
    assert client.post('/api/models/script/test').json()['ok']
    assert client.put('/api/models/script',json={'name':'owner chosen string'}).status_code==200
    assert client.get('/api/updates').status_code==200 and client.get('/api/version').status_code==200


def test_secret_generation_and_symlink(service: Any,monkeypatch: Any) -> None:
    monkeypatch.delenv('DASHBOARD_TOKEN',raising=False)
    from guideforge.server.security import dashboard_token,safe_path,ServiceError
    token=dashboard_token('192.0.2.20',service.root);assert token and token in (service.root/'.env').read_text(encoding='utf-8')
    write(service.data/'logs/app.log','app',token,config=service.config);assert token not in (service.data/'logs/app.log').read_text(encoding='utf-8')
    directory=service.data/'escape';outside=service.root/'outside';outside.mkdir()
    try:directory.symlink_to(outside,target_is_directory=True)
    except OSError:pytest.skip('Symbolic links are not permitted on this Windows account')
    with pytest.raises(ServiceError):safe_path(service.data,'escape')


def test_style_schema_and_prompt_missing(client: Any,service: Any) -> None:
    assert client.put('/api/styles/default/files/visual.json',json={'content':'{"camera":{"intensity":2}}'}).status_code==400
    assert client.put('/api/styles/default/files/voice.json',json={'content':'{"rate":"slow"}'}).status_code==400
    text=client.get('/api/prompts/script').json()['content']
    import re
    changed=re.sub(r'{{[^{}]+}}','removed',text,count=1)
    assert client.put('/api/prompts/script',json={'content':changed}).status_code==400


def test_emit_failure_does_not_abort_and_windows_opener(service: Any,monkeypatch: Any) -> None:
    import guideforge.activity as activity
    monkeypatch.setattr(activity,'database',lambda *a:(_ for _ in ()).throw(RuntimeError('busy fixture')))
    assert emit(None,'warning','a warning',config=service.config,root=service.root) is None
    import guideforge.platform_utils as platform
    opened=[];monkeypatch.setattr(platform,'is_windows',lambda:True);monkeypatch.setattr(platform.os,'startfile',lambda value:opened.append(value),raising=False)
    platform.open_folder(service.data);assert opened==[str(service.data)]


def test_owner_edits_reach_pipeline_and_exports(client: Any,service: Any) -> None:
    job=service.create_job({'link':'https://example.test/edited-export'})['id'];run_job(job,config=service.config,root=service.root)
    script=client.get(f'/api/jobs/{job}/stages/script').json();beats=script['beats'];beats[0]['text']=beats[0]['text'].replace('Cut','Stop')
    response=client.patch(f'/api/jobs/{job}/script',json={'beats':beats});assert response.status_code==200,response.text
    assert run_job(job,config=service.config,root=service.root)=='awaiting_review'
    assert client.get(f'/api/jobs/{job}/stages/script').json()['beats'][0]['text']==beats[0]['text']
    response=client.patch(f'/api/jobs/{job}/packaging',json={'packages':{'youtube':{'title':'The owner edited this title'}}});assert response.status_code==200,response.text
    assert run_job(job,config=service.config,root=service.root)=='awaiting_review'
    from guideforge.core.jobs import approve_job
    approve_job(job,config=service.config,root=service.root)
    assert run_job(job,config=service.config,root=service.root)=='published'
    exported=json.loads((service.data/'exports'/job/'youtube/post.json').read_text(encoding='utf-8'));assert exported['title']=='The owner edited this title'


def test_job_readers_do_not_close_worker_logging(service: Any) -> None:
    from guideforge.logging_setup import setup_logging
    job=service.create_job({'link':'https://example.test/log-isolation'})['id'];folder=service.job_dir(job)
    worker=setup_logging(service.data,folder);reader=setup_logging(service.data,folder)
    for handler in reader.handlers[:]:reader.removeHandler(handler);handler.close()
    worker.info('worker remains connected')
    assert 'worker remains connected' in (folder/'terminal.log').read_text(encoding='utf-8')
    for handler in worker.handlers[:]:worker.removeHandler(handler);handler.close()


def test_live_tail_ring_keeps_file_ids(service: Any) -> None:
    from collections import deque
    job=service.create_job({'link':'https://example.test/ring'})['id']
    with scope(service.config,service.root,job) as runtime:
        runtime.terminal_ring=deque(maxlen=2);service.running_logs[job]=runtime
        with scope(service.config,service.root,job):
            write(service.job_dir(job)/'terminal.log','app','one\ntwo\nthree',config=service.config)
        first=runtime.terminal_ring[0]['id'];tail=service.terminal(job,after=first);assert len(tail)==1 and tail[0]['line'].endswith('three')
        assert len(service.terminal(job,after=-1))>len(runtime.terminal_ring)
        service.running_logs.pop(job)


def test_app_mirror_does_not_mix_terminal_offsets(service: Any) -> None:
    from collections import deque
    job=service.create_job({'link':'https://example.test/tail-separation'})['id']
    with scope(service.config,service.root,job) as runtime:
        runtime.terminal_ring=deque(maxlen=100)
        write(service.data/'logs/app.log','app','app-only line',config=service.config)
        assert not runtime.terminal_ring
        write(service.job_dir(job)/'terminal.log','app','job-only line',config=service.config)
        assert len(runtime.terminal_ring)==1
