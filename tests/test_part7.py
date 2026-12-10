"""Portable manifest, copied assets, process safety and local-only render checks."""
from __future__ import annotations
import json
import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from subprocess import CompletedProcess
from typing import Any
import pytest
import numpy as np
from PIL import Image
from guideforge.config import get_config
from guideforge.core.context import JobContext
from guideforge.core.registry import get_stages
from guideforge.core.stage import StageResult
from guideforge.db.connection import connect,migrate
from guideforge.errors import RenderError,ValidationFailure,ToolError
from guideforge.motion_demo import build_demo
from guideforge.render_assets import shadow_image,subject_center,prepare_public,motion_defaults
from guideforge.render_manifest import build_manifest,validate_manifest,cap_overlap
from guideforge.render import command,progress_fraction,probe_output,render_video,renderer_available
from guideforge.subprocess_utils import run_streaming


def render_context(root: Path,cfg: Any) -> JobContext:
    job=root/'data/jobs/render_test';job.mkdir(parents=True)
    dirs={name:job/f'{number:02}_{name}/v1' for name,number in [('scene_plan',6),('voice',7),('visuals',8),('render',9)]}
    for path in dirs.values():path.mkdir(parents=True)
    fg=Image.new('RGBA',(100,100),(200,20,10,0));alpha=np.zeros((100,100),dtype=np.uint8);alpha[20:40,60:80]=255;fg.putalpha(Image.fromarray(alpha))
    fg.save(dirs['visuals']/'fg.png');Image.new('RGB',(100,100),'navy').save(dirs['visuals']/'image.png')
    scene=lambda i:{'id':f's{i}','layout':'full_image','visual':{'depth_hint':'foreground_subject'},'camera':{'move':'push_in','intensity':0.5,'focus':'subject'},'transition_out':'fade','text_stack':[],'beat_ids':[f'b{i}']}
    plan={'scenes':[scene(1),scene(2)]}
    timeline={'duration_ms':2000,'scenes':[{'id':'s1','start_ms':0,'end_ms':100},{'id':'s2','start_ms':100,'end_ms':2000}]}
    words=[{'word':'route','start_ms':10,'end_ms':90,'beat_id':'b1','scene_id':'s1','emphasis':True}]
    visuals={'scenes':[{'scene_id':f's{i}','kind':'generated','image':'image.png','depth':None,'fg':'fg.png','bg':'image.png','background_video':None} for i in [1,2]]}
    for path,data in [(dirs['scene_plan']/'scene_plan.json',plan),(dirs['voice']/'timeline.json',timeline),(dirs['voice']/'words.json',words),(dirs['visuals']/'visuals.json',visuals)]:path.write_text(json.dumps(data),encoding='utf-8')
    db=connect(root/'data/guideforge.db');migrate(db)
    from guideforge.core.hashing import load_style
    style,_=load_style(root/'style')
    ctx=JobContext('render_test',job,cfg,style,{},db,logging.getLogger('test'));ctx.root=root;ctx.directories=dirs
    ctx.results={name:StageResult(files={'json':filename}) for name,filename in [('scene_plan','scene_plan.json'),('visuals','visuals.json')]}
    return ctx


def test_manifest_assets_caps_and_centroid(workspace: Any) -> None:
    root,cfg=workspace;ctx=render_context(root,cfg);warnings=[]
    try:
        manifest=build_manifest(ctx,warnings=warnings)
        validate_manifest(manifest);a,b=manifest['scenes']
        assert a['start_f']==0 and a['end_f']==b['start_f']==3 and b['end_f']==60
        assert b['in_overlap_f']==a['out_overlap_f']==1 and warnings
        assert b['transition_in']=={'type':'fade','frames':1}
        assert a['camera']['subject_center']==pytest.approx([0.695,0.295])
        assert a['words'][0]['start_f']==0 and a['words'][0]['end_f']==3
        for scene in manifest['scenes']:
            for key in ['image','fg','bg','shadow']:
                path=ctx.stage_dir('render')/'public'/scene[key]
                assert path.is_file() and not path.is_symlink() and '\\' not in scene[key]
        with Image.open(ctx.stage_dir('render')/'public'/a['shadow']) as shadow:
            assert shadow.mode=='RGBA' and shadow.getchannel('R').getextrema()==(0,0)
        manifest['scenes'][0]['camera']['subject_center']=[2,0.5]
        with pytest.raises(ValidationFailure,match='scenes.0.camera.subject_center.0'):validate_manifest(manifest)
    finally:ctx.db.close()


def test_missing_file_names_scene(workspace: Any) -> None:
    root,cfg=workspace;ctx=render_context(root,cfg)
    try:
        (ctx.stage_dir('visuals')/'image.png').unlink()
        with pytest.raises(RenderError,match='Scene s1.*image.png'):build_manifest(ctx)
    finally:ctx.db.close()


def test_shadow_alpha_only_and_empty_centroid(tmp_path: Path) -> None:
    image=Image.new('RGBA',(20,20),(255,100,50,0));image.putpixel((10,10),(255,100,50,255));image.save(tmp_path/'fg.png')
    shadow_image(tmp_path/'fg.png',tmp_path/'shadow.png',1)
    with Image.open(tmp_path/'shadow.png') as shadow:
        pixels=np.asarray(shadow);assert not pixels[:,:,:3].any() and pixels[10,10,3]>pixels[0,0,3]
    assert subject_center(None)==[0.5,0.5]
    Image.new('RGBA',(20,20),(0,0,0,0)).save(tmp_path/'empty.png')
    assert subject_center(tmp_path/'empty.png')==[0.5,0.5]


def test_manifest_contiguity_and_motion_validation(workspace: Any) -> None:
    root,cfg=workspace;ctx=render_context(root,cfg)
    try:
        data=build_manifest(ctx);data['scenes'][1]['start_f']+=1
        with pytest.raises(ValidationFailure,match='gap or overlap'):validate_manifest(data)
        data=build_manifest(ctx);data['style']['motion']['fov']=0
        with pytest.raises(ValidationFailure,match='style.motion.fov'):validate_manifest(data)
    finally:ctx.db.close()


@pytest.mark.parametrize('style_path',['out file.mp4','windows'])
def test_command_arguments(workspace: Any,monkeypatch: Any,style_path: str) -> None:
    root,cfg=workspace
    import guideforge.render as module
    monkeypatch.setattr(module,'find_node',lambda:'node')
    monkeypatch.setattr(module,'cli_path',lambda root:Path('portable-cli.js'))
    from pathlib import PureWindowsPath
    output=Path(str(PureWindowsPath(root/'render space/out.mp4'))) if style_path=='windows' else Path(style_path)
    args=command('render',root/'props.json',root/'public',output,0.5,'angle',cfg,frames=(0,29),root=root)
    assert isinstance(args,list) and args[:4]==['node','portable-cli.js','render','src/index.ts']
    assert '--frames=0-29' in args and '--muted' in args and '--pixel-format=yuv420p' in args
    assert any(arg.startswith('--props=') for arg in args)


def test_progress_and_probe_mismatch(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    assert progress_fraction('Rendered 20/100')==0.2 and progress_fraction('bad') is None
    import guideforge.render as module
    monkeypatch.setattr(module.shutil,'which',lambda name:'ffprobe')
    payload={'streams':[{'nb_read_frames':'90','width':270,'height':480,'r_frame_rate':'30/1','duration':'3'}]}
    monkeypatch.setattr(module,'run_command',lambda *a,**kw:SimpleNamespace(stdout=json.dumps(payload)))
    manifest={'duration_frames':90,'width':270,'height':480,'fps':30}
    assert probe_output(root/'file.mp4',manifest)['frames']==90
    payload['streams'][0]['width']=271
    with pytest.raises(RenderError,match='mismatch'):probe_output(root/'file.mp4',manifest)


def test_dry_skip_when_node_missing(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;ctx=render_context(root,cfg)
    import guideforge.stages.s09_render as module
    monkeypatch.setattr(module,'renderer_available',lambda root:False)
    try:
        result=get_stages()[8].run(ctx)
        assert result.status=='skipped' and 'Node' in result.warnings[0]
        cfg.providers.image='codex_imagegen'
        with pytest.raises(RenderError,match='Node'):get_stages()[8].run(ctx)
    finally:ctx.db.close()


def test_demo_vocab_coverage(workspace: Any) -> None:
    root,cfg=workspace;data=build_demo(root/'demo',cfg,root,0.3)
    vocab=json.loads((root/'config/motion_vocab.json').read_text(encoding='utf-8'))
    assert {s['camera']['move'] for s in data['scenes']}==set(vocab['camera_moves'])
    assert {s['transition_in']['type'] for s in data['scenes']}==set(vocab['transitions'])
    assert {s['layout'] for s in data['scenes']}=={'full_image','split'}


@pytest.fixture
def node_stub(workspace: Any,monkeypatch: Any) -> Any:
    root,cfg=workspace
    fakes=Path(__file__).parent/'fakes'
    monkeypatch.setenv('PATH',str(fakes)+os.pathsep+os.environ.get('PATH',''))
    monkeypatch.setenv('GUIDEFORGE_STUB_PYTHON',sys.executable)
    monkeypatch.setenv('STUB_NODE_RECORD',str(root/'node_calls.json'))
    folder=root/'remotion/node_modules/@remotion/cli';folder.mkdir(parents=True)
    (folder/'package.json').write_text('{"bin":{"remotion":"cli.js"}}',encoding='utf-8');(folder/'cli.js').write_text('// fixture',encoding='utf-8')
    manifest=root/'manifest.json';manifest.write_text('{}',encoding='utf-8')
    return root,cfg,manifest


@pytest.mark.render_stub
def test_gl_fallback_with_stub_node(node_stub: Any,monkeypatch: Any) -> None:
    root,cfg,manifest=node_stub
    import guideforge.render as module
    monkeypatch.setenv('STUB_NODE_GL_FAIL','1');monkeypatch.setattr(module,'probe_output',lambda *a,**kw:{})
    updates=[];result=render_video(manifest,root/'public',root/'made.mp4',config=cfg,root=root,report=updates.append)
    assert result.gl=='swangle' and 'rendered with software GL (slow)' in result.warnings
    calls=json.loads((root/'node_calls.json').read_text(encoding='utf-8'))
    assert len(calls)==2 and '--gl=angle' in calls[0] and '--gl=swangle' in calls[1]
    assert len([u for u in updates if 'Rendered' in u])>=10


@pytest.mark.render_stub
def test_other_errors_do_not_retry(node_stub: Any,monkeypatch: Any) -> None:
    root,cfg,manifest=node_stub;monkeypatch.setenv('STUB_NODE_ERROR','1')
    with pytest.raises(RenderError,match='Asset is missing'):render_video(manifest,root/'public',root/'none.mp4',config=cfg,root=root)
    assert len(json.loads((root/'node_calls.json').read_text(encoding='utf-8')))==1


@pytest.mark.render_stub
def test_stream_timeout(node_stub: Any,monkeypatch: Any) -> None:
    root,cfg,manifest=node_stub;monkeypatch.setenv('STUB_NODE_SLEEP','10')
    import shutil
    node=shutil.which('node')
    with pytest.raises(ToolError,match='process tree terminated'):run_streaming([node,'noop'],0.1,lambda line:None,cwd=root)


@pytest.mark.needs_node
def test_tiny_real_render(tmp_path: Path) -> None:
    """Only already-installed local browser/packages; this check never downloads."""
    from guideforge.paths import repo_root
    from guideforge.subprocess_utils import run_command
    from guideforge.render import find_node
    root=repo_root()
    if not renderer_available(root):pytest.skip('Local Node/Remotion missing')
    try:run_command([find_node(),str(root/'remotion/scripts/browser-status.mjs')],timeout=10,cwd=root/'remotion')
    except ToolError:pytest.skip('Remotion browser not ensured')
    cfg=get_config().model_copy(deep=True);cfg.video.vertical.width=270;cfg.video.vertical.height=480
    data=build_demo(tmp_path,cfg,root,0.3)
    # Large uncompressed inputs reproduce the late-texture race found in real stills.
    for asset in (tmp_path/'public/scenes'/data['scenes'][0]['id']).glob('*.png'):
        with Image.open(asset) as image:
            large=image.resize((1080,1920))
        large.save(asset,compress_level=0)
    data['scenes']=data['scenes'][:1];data['scenes'][0].update(start_f=0,end_f=90,out_overlap_f=0);data['duration_frames']=90
    (tmp_path/'render_manifest.json').write_text(json.dumps(data),encoding='utf-8')
    result=render_video(tmp_path/'render_manifest.json',tmp_path/'public',tmp_path/'tiny.mp4',config=cfg,root=root)
    assert result.gl in {'angle','swangle'} and (tmp_path/'tiny.mp4').stat().st_size>1000

    from guideforge.media import extract_frame
    extract_frame(tmp_path/'tiny.mp4',0.5,tmp_path/'check.png')
    with Image.open(tmp_path/'check.png') as image:
        pixels=np.asarray(image.convert('RGB'),dtype=np.float32)
    assert pixels.mean()>40 and pixels.std()>15, '3D textures must be visible, not just valid MP4 metadata'
