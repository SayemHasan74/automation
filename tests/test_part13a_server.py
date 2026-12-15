"""Offline coverage for the Part 13A dashboard transport additions."""
import json
from pathlib import Path
from typing import Any
import pytest
from fastapi.testclient import TestClient
from guideforge.service import AppService
from guideforge.server.app import create_app
from guideforge.dashboard_service import DashboardService


@pytest.fixture
def service(workspace: Any, monkeypatch: Any) -> AppService:
    monkeypatch.setenv('DASHBOARD_TOKEN','')
    monkeypatch.setattr('guideforge.operations.git_status',lambda *a,**kw:{'commit':'test','updates':0})
    root, config=workspace
    return AppService(config,root,dry_run=True)


@pytest.fixture
def client(service: AppService) -> Any:
    with TestClient(create_app(service),base_url='http://localhost',client=('127.0.0.1',50000)) as value:
        yield value


def test_counts_and_status_filters(client: Any,service: AppService) -> None:
    empty=client.get('/api/jobs/counts').json()
    assert empty['total']==0 and empty['awaiting_review']==0
    first=client.post('/api/jobs',json={'link':'https://example.test/a'}).json()['id']
    client.post('/api/jobs',json={'link':'https://example.test/b'})
    db=service.db()
    with db:db.execute("UPDATE jobs SET status='failed',error=? WHERE id=?",('Traceback\nReadable failure',first))
    db.close()
    counts=client.get('/api/jobs/counts').json()
    assert counts['queued']==counts['failed']==1 and counts['total']==2
    rows=client.get('/api/jobs',params={'status':'queued,failed'}).json()
    assert {row['status'] for row in rows}=={'queued','failed'}
    assert len(client.get('/api/jobs',params={'status':'queued'}).json())==1
    job=client.get('/api/jobs/'+first).json()
    assert job['last_error']=='Readable failure'
    assert len(job['resumable_stages'])==13 and 'voice' in job['resumable_stages']
    assert client.get('/api/jobs',params={'status':"queued') OR 1=1 --"}).json()==[]


def test_login_cookie_bearer_logout_and_csp(service: AppService,monkeypatch: Any) -> None:
    service.config.dashboard.host='192.0.2.10'
    monkeypatch.setenv('DASHBOARD_TOKEN','test-only-token')
    with TestClient(create_app(service),base_url='http://192.0.2.10') as client:
        assert client.get('/api/jobs/counts').status_code==401
        assert "script-src 'self'" in client.get('/api/jobs/counts').headers['content-security-policy']
        assert client.post('/api/login',json={'token':'wrong'}).status_code==401
        result=client.post('/api/login',json={'token':'test-only-token'})
        assert result.status_code==200
        cookie=result.headers['set-cookie']
        assert 'HttpOnly' in cookie and 'SameSite=strict' in cookie
        assert 'test-only-token' not in cookie
        assert client.get('/api/jobs/counts').status_code==200
        assert "script-src 'self'" in client.get('/api/state').headers['content-security-policy']
        assert client.post('/api/logout').status_code==200
        assert client.get('/api/jobs/counts').status_code==401
        assert client.get('/api/jobs/counts',headers={'Authorization':'Bearer test-only-token'}).status_code==200
        assert client.post('/api/login',json={'token':'test-only-token'},headers={'Origin':'https://evil.test'}).status_code==403


def test_login_limit(service: AppService,monkeypatch: Any) -> None:
    service.config.dashboard.host='192.0.2.10'
    monkeypatch.setenv('DASHBOARD_TOKEN','test-only-token')
    with TestClient(create_app(service),base_url='http://192.0.2.10') as client:
        for _ in range(10):assert client.post('/api/login',json={'token':'wrong'}).status_code==401
        assert client.post('/api/login',json={'token':'test-only-token'}).status_code==429


def test_loopback_without_login(service: AppService,monkeypatch: Any) -> None:
    monkeypatch.setenv('DASHBOARD_TOKEN','test-only-token')
    with TestClient(create_app(service),base_url='http://localhost',client=('127.0.0.1',50000)) as client:
        assert client.get('/api/platforms').status_code==200


def test_voices_cache_filter_and_preview(client: Any,service: AppService,monkeypatch: Any) -> None:
    calls=[]
    async def voices() -> list[dict[str,str]]:
        calls.append(True)
        return [{'ShortName':'TestVoice','Locale':'en-GB','Gender':'Male'},{'ShortName':'OtherVoice','Locale':'fr-FR','Gender':'Female'}]
    monkeypatch.setattr('guideforge.providers.tts.edge_tts.list_edge_voices',voices)
    assert client.get('/api/voices?lang=en').json()==[{'name':'TestVoice','locale':'en-GB','gender':'Male'}]
    assert len(client.get('/api/voices').json())==2 and len(calls)==1
    preview=client.post('/api/voices/preview',json={'voice':'TestVoice','rate':'+0%','pitch':'+0Hz'})
    assert preview.status_code==200
    assert preview.json()['fake'] and preview.json()['duration_ms']>0
    assert client.get(preview.json()['url']).content.startswith(b'RIFF')
    assert client.post('/api/voices/preview',json={'voice':'x','rate':'bad'}).status_code==400
    assert client.get('/api/voice-previews/missing.wav').status_code==404
    assert client.get('/api/voice-previews/secret.json').status_code==404


def test_voices_unavailable(client: Any,monkeypatch: Any) -> None:
    async def unavailable() -> list:
        raise OSError('sensitive upstream details')
    monkeypatch.setattr('guideforge.providers.tts.edge_tts.list_edge_voices',unavailable)
    response=client.get('/api/voices')
    assert response.status_code==503 and 'sensitive' not in response.text


def test_platform_modes_no_network_or_secrets(client: Any,monkeypatch: Any) -> None:
    monkeypatch.setenv('FACEBOOK_PAGE_ID','fixture-page')
    monkeypatch.setenv('FACEBOOK_PAGE_TOKEN','private-fixture-value')
    result=client.get('/api/platforms')
    platforms=result.json()
    assert platforms['youtube']['modes']==['export','api_private','api_public']
    assert platforms['facebook']['modes']==['export','api_draft','api_public']
    assert platforms['instagram']['modes']==['export','api_public']
    assert platforms['tiktok']['modes']==['export','api_draft']
    assert platforms['facebook']['configured']
    assert platforms['youtube']['limits']['title_max']==100
    assert all(p['enabled'] and p['default_mode']=='export' for p in platforms.values())
    assert 'private-fixture-value' not in result.text


def test_link_duplicates_and_invalid(client: Any) -> None:
    link='https://www.instagram.com/reel/TEST123/'
    job=client.post('/api/jobs',json={'link':link}).json()['id']
    result=client.get('/api/check-link',params={'url':link+'?utm_source=test'}).json()
    assert result['source_key']=='instagram:TEST123'
    assert result['duplicate']['id']==job and result['duplicate']['created_at']
    assert result['topic_warning']
    assert client.get('/api/check-link',params={'url':'https://example.test/fresh'}).json()['duplicate'] is None
    assert client.get('/api/check-link',params={'url':'local.mp4'}).status_code==400


def test_overrides_files_and_errors(client: Any,service: AppService) -> None:
    job=client.post('/api/jobs',json={'link':'https://example.test/override'}).json()['id']
    url='/api/jobs/'+job
    result=client.put(url+'/voice-override',json={'voice':'CustomVoice','rate_pct':-8,'pitch_hz':2})
    assert result.json()=={'saved':True,'from_stage':'voice'}
    assert json.loads((service.job_dir(job)/'voice_override.json').read_text(encoding='utf-8'))=={'voice':'CustomVoice','rate':'-8%','pitch':'+2Hz'}
    assert client.put(url+'/audio-override',json={'music_gain_db':-18,'sfx_gain_db':-9}).json()['from_stage']=='render'
    assert json.loads((service.job_dir(job)/'audio_override.json').read_text(encoding='utf-8'))=={'music_volume_db':-18,'sfx_volume_db':-9}
    assert client.put(url+'/audio-override',json={'music_gain_db':-22}).status_code==200
    assert json.loads((service.job_dir(job)/'audio_override.json').read_text(encoding='utf-8'))['sfx_volume_db']==-9
    for path,body in [('voice',{'rate_pct':True}),('voice',{'pitch_hz':101}),('voice',{'unknown':1}),('audio',{'music_track':'x','music_mood':'calm'}),('audio',{'sfx_gain_db':999}),('audio',{})]:
        assert client.put(url+'/'+path+'-override',json=body).status_code==400
    assert client.put('/api/jobs/unknown/voice-override',json={'voice':'x'}).status_code==404


def test_rules_active_style(client: Any,service: AppService) -> None:
    result=client.post('/api/rules',json={'text':'Keep important guide locations unchanged.'})
    assert result.status_code==200 and result.json()['saved']
    path=service.root/'style/feedback_rules.md'
    assert path.read_text(encoding='utf-8').count('Keep important guide locations unchanged.')==1
    assert client.post('/api/rules',json={'text':'Keep important guide locations unchanged.'}).json()['saved']
    assert path.read_text(encoding='utf-8').count('Keep important guide locations unchanged.')==1
    assert client.post('/api/rules',json={'text':'line one\nline two'}).status_code==400
    assert client.post('/api/rules',json={'text':123}).status_code==400
    assert client.post('/api/rules',json={'text':'x','style':'../../outside'}).status_code==400


def test_preview_live_unfinished_and_open_relative(client: Any,service: AppService,monkeypatch: Any,tmp_path: Path) -> None:
    job=client.post('/api/jobs',json={'link':'https://example.test/preview'}).json()['id']
    assert client.get('/api/jobs/'+job+'/live-preview').json()=={'url':None}
    folder=service.job_dir(job)/'08_visuals/v1'
    folder.mkdir(parents=True)
    (folder/'image.png').write_bytes(b'fixture-image')
    (folder/'depth.png').write_bytes(b'depth-is-not-a-preview')
    preview=client.get('/api/jobs/'+job+'/live-preview').json()['url']
    assert preview.endswith('/08_visuals/v1/image.png') and client.get(preview).content==b'fixture-image'
    log=tmp_path/'opened.txt'
    monkeypatch.setenv('GUIDEFORGE_TEST_OPEN_LOG',str(log))
    result=client.post('/api/open',json={'kind':'job','id':job,'relative':'08_visuals/v1/image.png'})
    assert result.json()['opened'] and log.read_text(encoding='utf-8').strip()==str(folder)
    assert client.post('/api/open',json={'kind':'job','id':job,'relative':'../outside'}).status_code==403
    assert client.post('/api/open',json={'kind':'job','id':job,'relative':'.env'}).status_code==403
    assert not service.open_folder({'kind':'job','id':job},'192.0.2.50')['opened']
    assert len(log.read_text(encoding='utf-8').splitlines())==1


def test_shared_draft_uploads_overrides_and_discard(client: Any,service: AppService) -> None:
    from PIL import Image
    from io import BytesIO
    buffer=BytesIO();Image.new('RGB',(64,64),'purple').save(buffer,format='PNG')
    upload=client.post('/api/uploads?purpose=image',files={'file':('own.png',buffer.getvalue(),'image/png')}).json()
    result=client.put('/api/draft',json={'notes':'Make this clear','source':'https://example.test/draft','style':'default','model_override':'free text choice','overrides':{'rate':'-8%'},'media':[{'upload_id':upload['id'],'mode':'as_is','own':True}],'uploads':[]})
    assert result.status_code==200,result.text
    data=json.loads(client.get('/api/draft').json()['files_json'])
    assert data['media'][0]['mode']=='as_is' and data['overrides']['rate']=='-8%'
    job=client.post('/api/jobs',json={'link':'https://example.test/draft','draft_media':True}).json()['id']
    assert len(service.media(job))==1 and service.media(job)[0]['own']
    assert client.put('/api/draft',json={'media':[{'upload_id':upload['id'],'mode':'as_is','own':False}]}).status_code==400
    assert client.put('/api/draft',json={'files_json':'[]'}).status_code==400
    assert client.put('/api/draft',json={'discard':True}).json() is None
    assert client.get('/api/draft').json() is None


def test_instructions_only_job_and_invalid_resume(client: Any,service: AppService) -> None:
    from guideforge.core.pipeline import run_job
    job=client.post('/api/jobs',json={'notes':'Make a useful GTA driving guide.'}).json()['id']
    assert client.get('/api/jobs/'+job).json()['source_key'].startswith('brief:')
    run_job(job,config=service.config,root=service.root,up_to='scene_plan')
    assert client.get('/api/jobs/'+job+'/stages/script').status_code==200
    summary=client.get('/api/jobs/'+job).json()
    assert summary['pipeline'][0]['status']=='skipped' and summary['pipeline'][1]['status']=='skipped'
    assert client.post('/api/jobs/'+job+'/resume',json={'from_stage':'not-a-stage'}).status_code==400


def test_global_history_assets_and_before_cursor(client: Any,service: AppService) -> None:
    from guideforge.terminal import write
    job=service.create_job({'link':'https://example.test/cursors'})['id']
    assert client.get('/api/events').status_code==200
    assert client.get('/api/session').json()['local']
    assert client.get('/api/music-moods').status_code==200
    font=next((service.root/'assets/fonts').glob('*.woff'))
    assert client.get('/api/assets/files/fonts/'+font.name).status_code==200
    assert client.get('/api/assets/files/secrets/key.txt').status_code==400
    path=service.job_dir(job)/'terminal.log'
    write(path,'app','first\nsecond\nthird',config=service.config)
    rows=client.get('/api/jobs/'+job+'/terminal').json()
    before=client.get('/api/jobs/'+job+'/terminal',params={'before':rows[-1]['id'],'limit':1}).json()
    assert len(before)==1 and 'second' in before[0]['line']
    assert client.get('/api/jobs/'+job+'/terminal',params={'before':-1}).status_code==400
