"""Optional real-browser acceptance: local fake-provider server and real rendering."""
import importlib.util
import json
import os
import socket
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any
import pytest

pytestmark=pytest.mark.browser

@pytest.fixture(scope='module')
def browser_server(tmp_path_factory: Any) -> Any:
    if importlib.util.find_spec('playwright') is None:pytest.skip('Install optional Playwright to run browser tests')
    from playwright.sync_api import sync_playwright
    from guideforge.paths import repo_root
    from guideforge.subprocess_utils import launch_detached
    from guideforge.platform_utils import terminate_pid
    root=repo_root();folder=tmp_path_factory.mktemp('dashboard-browser');opened=folder/'opened.txt'
    with sync_playwright() as runtime:
        if not Path(runtime.chromium.executable_path).is_file():pytest.skip('Run python -m playwright install chromium')
    if not (root/'remotion/node_modules').is_dir():pytest.skip('Install Remotion to test playable videos')
    import shutil
    if not shutil.which('ffmpeg') or not shutil.which('node'):pytest.skip('Local renderer tools are not installed')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={key:value for key,value in os.environ.items() if not key.startswith('GUIDEFORGE__')}
    env.update({'PYTHONUTF8':'1','DASHBOARD_TOKEN':'','GUIDEFORGE__APP__DATA_DIR':str(folder/'data'),'GUIDEFORGE__DASHBOARD__PORT':str(port),'GUIDEFORGE__VIDEO__VERTICAL__WIDTH':'320','GUIDEFORGE__VIDEO__VERTICAL__HEIGHT':'568','GUIDEFORGE__IMAGES__GEN_VERTICAL':'[128,224]','GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY':'100','GUIDEFORGE__LIMITS__MAX_LLM_CALLS_PER_DAY':'1000','GUIDEFORGE_TEST_OPEN_LOG':str(opened)})
    pid=launch_detached([sys.executable,'run.py','serve','--dry-run'],cwd=root,output=folder/'server.log',options={'env':env})
    base=f'http://127.0.0.1:{port}'
    try:
        for _ in range(150):
            try:
                with urllib.request.urlopen(base+'/api/state',timeout=1) as response:
                    if response.status==200:break
            except OSError:time.sleep(.2)
        else:pytest.fail((folder/'server.log').read_text(encoding='utf-8')[-4000:])
        yield base,folder,root,opened
    finally:terminate_pid(pid)

@pytest.mark.parametrize('viewport',[{'width':1440,'height':900},{'width':390,'height':844}],ids=['desktop','phone'])
def test_dashboard_owner_flow(browser_server: Any,viewport: dict[str,int]) -> None:
    from playwright.sync_api import sync_playwright,expect
    from PIL import Image
    base,folder,root,opened=browser_server
    screenshots=root/'docs/ui_screens';screenshots.mkdir(exist_ok=True)
    suffix='phone' if viewport['width']<900 else 'desktop'
    fixture=folder/'owner.png';Image.new('RGB',(160,90),(82,41,118)).save(fixture)
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(headless=True)
        context=browser.new_context(viewport=viewport,permissions=['clipboard-read','clipboard-write'])
        page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        # Discovery is an explicit offline fixture. Production still calls the Part 5 listing.
        page.route('**/api/voices?lang=en',lambda route:route.fulfill(json=[{'name':'en-GB-RyanNeural','locale':'en-GB','gender':'Male'}]))
        page.goto(base);expect(page.get_by_role('heading',name='Videos',exact=True)).to_be_visible()
        page.screenshot(path=str(screenshots/f'home-{suffix}.png'),full_page=True)
        page.get_by_role('link',name='+ New video',exact=True).click()
        expect(page.get_by_role('heading',name='New video',exact=True)).to_be_visible()
        page.get_by_label('Instructions',exact=True).fill('Show a clear GTA route, keep the facts, and use the provided image.')
        page.get_by_label('Video link',exact=True).fill('https://www.instagram.com/reel/PART13'+suffix+'/')
        expect(page.get_by_label('Style',exact=True)).to_be_visible();page.get_by_label('Style',exact=True).select_option('default')
        page.locator('input[type=file][accept="image/*"]').set_input_files(str(fixture))
        expect(page.get_by_text('owner.png',exact=True)).to_be_visible(timeout=15000)
        page.screenshot(path=str(screenshots/f'new-{suffix}.png'),full_page=True)
        page.get_by_role('button',name='Make video',exact=True).click()
        page.wait_for_url('**/#/job/**',timeout=30000)
        job=page.url.split('/job/')[1].split('/')[0]
        expect(page.locator('.stage-button')).to_have_count(13)
        expect(page.get_by_test_id('human-log').locator('li').first).to_be_visible(timeout=30000)
        page.screenshot(path=str(screenshots/f'job-running-{suffix}.png'),full_page=True)
        expect(page.get_by_test_id('terminal-log').locator('div').first).to_be_visible(timeout=180000)
        expect(page.get_by_role('button',name='Approve',exact=True)).to_be_enabled(timeout=300000)
        video=page.locator('aside video');expect(video).to_be_visible()
        page.wait_for_function('() => document.querySelector("aside video")?.duration>0',timeout=30000)
        video.evaluate('(video)=>video.play()');video.evaluate('(video)=>video.pause()')
        expect(page.locator('[role=tabpanel] .quality-checks').get_by_text('Quality checks appear after rendering.',exact=True)).to_have_count(0,timeout=15000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(screenshots/f'job-finished-{suffix}.png'),full_page=True)
        page.get_by_role('tab',name='Script',exact=True).click()
        beat=page.get_by_label('Beat 1',exact=True);expect(beat).to_be_visible();beat.fill(beat.input_value().replace('Choose','Select'))
        page.get_by_role('button',name='Save script',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible(timeout=30000)
        page.get_by_role('dialog').get_by_role('button',name='Cancel',exact=True).click()
        page.get_by_role('tab',name='Texts',exact=True).click()
        caption=page.get_by_label('youtube caption',exact=True);expect(caption).to_be_visible();caption.fill(caption.input_value()+' Plan your next step.')
        expect(page.locator('.panel').filter(has=caption).get_by_text('Unsaved changes',exact=True)).to_be_visible()
        page.locator('.panel').filter(has=caption).get_by_role('button',name='Save texts',exact=True).click()
        expect(page.get_by_text('Texts saved',exact=True)).to_be_visible()
        dock=page.get_by_label('Tell the AI what to change',exact=True);dock.fill('Make the hook clearer and punchier while keeping the facts.')
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.locator('.changes-report').first).to_be_visible(timeout=300000)
        expect(page.get_by_role('button',name='Approve',exact=True)).to_be_enabled(timeout=300000)
        page.get_by_role('tab',name='Versions',exact=True).click()
        expect(page.get_by_role('button',name='Compare',exact=True)).to_be_visible()
        page.get_by_label('Stage',exact=True).select_option('script')
        page.get_by_role('button',name='Compare',exact=True).click();expect(page.locator('.changes-report').first).to_be_visible()
        # Pin the current script version, then wait for the queued cache check to reach review.
        version_section=page.locator('section.panel').filter(has=page.get_by_role('heading',name='script',exact=True))
        version_section.get_by_role('button',name='Use this version').last.click()
        page.get_by_role('dialog').get_by_role('button',name='Confirm',exact=True).click()
        expect(page.get_by_role('dialog')).to_have_count(0)
        expect(page.get_by_role('button',name='Approve',exact=True)).to_be_enabled(timeout=300000)
        page.get_by_role('button',name='Open folder',exact=True).first.click()
        for _ in range(100):
            if opened.is_file() and job in opened.read_text(encoding='utf-8'):break
            time.sleep(.1)
        assert job in opened.read_text(encoding='utf-8')
        # Simulate configured credentials in metadata only to test the public guard.
        original=page.request.get(base+'/api/platforms').json()
        configured={name:{**value,'configured':True} for name,value in original.items()}
        page.route('**/api/platforms',lambda route:route.fulfill(json=configured))
        page.get_by_role('button',name='Approve',exact=True).click()
        page.get_by_label('youtube mode',exact=True).select_option('api_public')
        expect(page.get_by_role('dialog').get_by_role('button',name='Confirm',exact=True)).to_be_disabled()
        page.get_by_label('Type YES to publish',exact=True).fill('YES')
        expect(page.get_by_role('dialog').get_by_role('button',name='Confirm',exact=True)).to_be_enabled()
        page.get_by_label('youtube mode',exact=True).select_option('export')
        expect(page.get_by_role('dialog').get_by_text('Export only',exact=True).first).to_be_attached()
        page.get_by_role('dialog').get_by_role('button',name='Confirm',exact=True).click()
        expect(page.get_by_text('Publishing finished',exact=True)).to_be_visible(timeout=120000)
        for platform in ['youtube','facebook','instagram','tiktok']:
            assert (folder/'data/exports'/job/platform/'post.json').is_file()
        page.get_by_role('dialog').get_by_role('button',name='Close',exact=True).click()
        page.get_by_role('link',name='Jobs',exact=True).first.click()
        expect(page.get_by_role('heading',name='Jobs',exact=True)).to_be_visible()
        page.screenshot(path=str(screenshots/f'jobs-{suffix}.png'),full_page=True)
        page.get_by_role('button',name='Running · Pause',exact=True).click()
        expect(page.get_by_role('button',name='Paused · Resume',exact=True)).to_be_visible()
        # Queue another job while paused and cancel it through the real Job page.
        queued=page.request.post(base+'/api/jobs',data={'link':'https://example.test/cancel-'+suffix}).json()['id']
        page.goto(base+'/#/job/'+queued+'/video')
        page.get_by_role('button',name='Cancel job',exact=True).click();page.get_by_role('dialog').get_by_role('button',name='Confirm',exact=True).click()
        expect(page.locator('.b-cancelled')).to_be_visible(timeout=10000)
        page.get_by_role('button',name='Paused · Resume',exact=True).click();expect(page.get_by_role('button',name='Running · Pause',exact=True)).to_be_visible()
        assert not errors,errors
        context.close();browser.close()
