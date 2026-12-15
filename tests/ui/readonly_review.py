"""Review saved real output through a disposable, read-only dashboard snapshot."""
import argparse
import json
import shutil
import socket
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any


def serve_snapshot(root: Path,folder: Path,port: int) -> None:
    import uvicorn
    from guideforge.config import load_config
    from guideforge.service import AppService
    from guideforge.server.app import create_app
    from fastapi.responses import JSONResponse
    cfg=load_config(root);cfg.app.data_dir=str(folder);cfg.dashboard.port=port;cfg.dashboard.host='127.0.0.1';cfg.schedule.enabled=False
    service=AppService(cfg,root)  # Deliberately never start the runner or scheduler.
    app=create_app(service,manage_service=False)
    @app.middleware('http')
    async def read_only(request: Any,call_next: Any) -> Any:
        if request.method not in {'GET','HEAD'}:return JSONResponse({'error':{'code':'read_only','message':'This saved-output review is read-only.'}},status_code=403)
        return await call_next(request)
    uvicorn.run(app,host='127.0.0.1',port=port,access_log=False,timeout_graceful_shutdown=2)


def main() -> None:
    root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
    parser=argparse.ArgumentParser();parser.add_argument('--serve-snapshot',type=Path);parser.add_argument('--port',type=int);args=parser.parse_args()
    if args.serve_snapshot:serve_snapshot(root,args.serve_snapshot,args.port);return
    source=root/'data';dbfile=source/'guideforge.db'
    if not dbfile.is_file():print('SKIP: no saved real database');return
    original=sqlite3.connect(dbfile.resolve().as_uri()+'?mode=ro',uri=True);original.row_factory=sqlite3.Row
    rows=original.execute("SELECT id,config_snapshot_json FROM jobs WHERE status IN ('awaiting_review','published') ORDER BY created_at DESC").fetchall()
    selected=next((r for r in rows if json.loads(r['config_snapshot_json'])['llm']['provider']!='fake' and any((source/'jobs'/r['id']).rglob('final.mp4'))),None)
    if selected is None:original.close();print('SKIP: no finished real video');return
    job=selected['id'];before={p.relative_to(source/'jobs'/job).as_posix():(p.stat().st_size,p.stat().st_mtime_ns) for p in (source/'jobs'/job).rglob('*') if p.is_file()}
    snapshot=root/'data/part13_real_review';snapshot.mkdir(parents=True,exist_ok=True)
    target=sqlite3.connect(snapshot/'guideforge.db');original.backup(target);target.close();original.close()
    shutil.copytree(source/'jobs'/job,snapshot/'jobs'/job,dirs_exist_ok=True)
    from guideforge.subprocess_utils import launch_detached
    from guideforge.platform_utils import terminate_pid
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    pid=launch_detached([sys.executable,str(Path(__file__).resolve()),'--serve-snapshot',str(snapshot),'--port',str(port)],cwd=root,output=snapshot/'server.log',options={})
    base=f'http://127.0.0.1:{port}';results=[]
    try:
        for _ in range(150):
            try:
                with urllib.request.urlopen(base+'/api/state',timeout=1) as response:
                    if response.status==200:break
            except OSError:time.sleep(.2)
        else:raise RuntimeError((snapshot/'server.log').read_text(encoding='utf-8')[-4000:])
        from playwright.sync_api import sync_playwright,expect
        with sync_playwright() as runtime:
            browser=runtime.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.route('**/api/voices?lang=en',lambda route:route.fulfill(json=[]))
            page.goto(base+'/#/job/'+job+'/video');expect(page.locator('.stage-button')).to_have_count(13)
            expect(page.get_by_test_id('human-log')).to_be_visible();expect(page.get_by_test_id('terminal-log')).to_be_visible()
            page.wait_for_function('() => document.querySelector("aside video")?.duration>0',timeout=30000)
            (root/'docs/ui_screens').mkdir(exist_ok=True);page.screenshot(path=str(root/'docs/ui_screens/real-job-desktop.png'),full_page=True)
            results.append('PASS: real saved video, pipeline and both logs')
            for name in ['Script','Scenes','Voice & audio','Texts','Versions','Files']:
                page.get_by_role('tab',name=name,exact=True).click()
                page.locator('[role=tabpanel] .loading').wait_for(state='hidden',timeout=30000)
                assert page.locator('[role=tabpanel] .form-error').count()==0,name
                results.append('PASS: saved '+name+' tab')
            assert not errors,errors
            browser.close()
    finally:terminate_pid(pid)
    after={p.relative_to(source/'jobs'/job).as_posix():(p.stat().st_size,p.stat().st_mtime_ns) for p in (source/'jobs'/job).rglob('*') if p.is_file()}
    assert before==after,'Real job files changed during review'
    results.append('PASS: original real job files unchanged; runner and scheduler never started')
    report={'job':job,'results':results};(root/'docs/ui_screens/real-review.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))

if __name__=='__main__':main()
