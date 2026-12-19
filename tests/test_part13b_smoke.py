"""One offline smoke check; no full render, accounts or real tools."""
from pathlib import Path
import os,shutil
from unittest.mock import patch
from fastapi.testclient import TestClient
from guideforge.config import load_config,get_platform_specs
from guideforge.service import AppService
from guideforge.server.app import create_app
from guideforge.core.pipeline import run_job
from PIL import Image
from io import BytesIO

def test_dashboard_management_and_fake_pipeline(tmp_path: Path) -> None:
    root=tmp_path;repo=Path(__file__).resolve().parents[1]
    for name in ('config','style','prompts'):
        shutil.copytree(repo/name,root/name,ignore=shutil.ignore_patterns('local.json','local_platforms.json','*.lock','.history'))
    (root/'assets/fonts').mkdir(parents=True)
    for file in (repo/'assets/fonts').glob('default_*.woff'):shutil.copyfile(file,root/'assets/fonts'/file.name)
    for kind in ('backgrounds','music','sfx'):(root/'assets'/kind).mkdir(parents=True)
    cfg=load_config(root);cfg.limits.max_videos_per_day=20
    service=AppService(cfg,root,dry_run=True)
    with patch('guideforge.operations.git_status',return_value={'available':False}),patch('guideforge.health.health',return_value=[{'name':'Smoke check','status':'ok','detail':'No real tools or accounts contacted.'}]),TestClient(create_app(service),base_url='http://localhost',client=('127.0.0.1',50000)) as c:
        for route in ('/api/state','/api/styles','/api/assets','/api/ideas','/api/schedule','/api/config/schema','/api/prompts','/api/topics/count','/api/usage/history','/api/backups','/api/disk','/api/health','/api/auth/youtube/status','/api/dashboard/access'):
            r=c.get(route);assert r.status_code==200,(route,r.text)
        r=c.post('/api/ideas',json={'link':'https://example.test/guide','note':'Smoke guide'});assert r.status_code==200,r.text
        idea=c.get('/api/ideas').json()[0]['id'];assert c.patch(f'/api/ideas/{idea}',json={'note':'Updated'}).status_code==200
        assert c.post(f'/api/ideas/{idea}/draft',json={'style':'default'}).status_code==200
        assert c.post('/api/styles',json={'name':'smoke-style','from':'default'}).status_code==200
        file='/api/styles/smoke-style/files/voice.json';assert c.put(file,json={'content':'{"voice":"Aiden","speaker":"Aiden","instruct":"clear and steady"}'}).status_code==200
        history=c.get(file+'/history').json();assert history
        assert c.post(file+'/restore',json={'version':history[0]['version']}).status_code==200
        assert c.put('/api/platforms/youtube/limits',json={'values':{'title_max':88}}).status_code==200
        assert get_platform_specs(root)['youtube']['title_max']==88
        image=BytesIO();Image.new('RGB',(48,48),'purple').save(image,format='PNG')
        upload=c.post('/api/uploads?purpose=image',files={'file':('background.png',image.getvalue(),'image/png')}).json()['id']
        assert c.post('/api/assets/backgrounds',json={'upload_id':upload}).status_code==200
        assert c.put('/api/assets/selection',json={'background':'background.png','profile':'smoke-style'}).status_code==200
        assert c.get('/api/assets/file/backgrounds/background.png').status_code==200
        assert c.post('/api/styles/smoke-style/preview').status_code==503
        old=os.environ.get('FACEBOOK_PAGE_TOKEN')
        try:
            response=c.put('/api/secrets',json={'key':'FACEBOOK_PAGE_TOKEN','value':'smoke-private-value'})
            assert response.status_code==200 and 'smoke-private-value' not in response.text
            assert c.put('/api/secrets',json={'key':'NOT_ALLOWED','value':'x'}).status_code==400
        finally:
            if old is None:os.environ.pop('FACEBOOK_PAGE_TOKEN',None)
            else:os.environ['FACEBOOK_PAGE_TOKEN']=old
        assert c.delete('/api/styles/default').status_code==409
        assert c.delete('/api/styles/smoke-style').status_code==200
        created=c.post('/api/jobs',json={'link':'https://example.test/pipeline'});assert created.status_code==200,created.text
        job=created.json()['id'];run_job(job,config=service.config,root=root,up_to='scene_plan')
        summary=c.get('/api/jobs/'+job).json();assert len([s for s in summary['pipeline'] if s['status'] in ('done','skipped','cached')])==6
        service.runner.current=job;assert c.post('/api/app/restart').status_code==409;service.runner.current=None
        print('PASS: management reads, idea/edit/draft, style save/history/restore/trash, assets, limit overrides, secret safety and the six-step fake pipeline. No video rendered.')
