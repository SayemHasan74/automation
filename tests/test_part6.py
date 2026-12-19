"""Part 6 contracts run on synthetic pixels and the existing local Codex stub."""
from __future__ import annotations
import hashlib
import json
import logging
import os
import sys
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from typing import Any
import numpy as np
import pytest
from PIL import Image
from rich.console import Console
from io import StringIO
from guideforge.assets import add_background,set_background,list_backgrounds,check_assets,music_choice,sfx_choice
from guideforge.core.context import JobContext
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.core.quota import Quota
from guideforge.core.registry import get_stages
from guideforge.core.stage import Stage,StageResult
from guideforge.db.connection import connect,migrate
from guideforge.errors import ImageError,QuotaExceeded,GuideForgeError,TransientError
from guideforge.layers import extract_layers
from guideforge.providers.depth.depth_anything import near_white,DepthAnything
from guideforge.providers.depth.fake import FakeDepth
from guideforge.providers.depth.gradient import GradientDepth
from guideforge.providers.image.codex_imagegen import CodexImagegen,reference_instruction
from guideforge.providers.image.fake import FakeImage
from guideforge.providers.llm.codex_runner import process_state
from guideforge.stages.s08_visuals import select_mode
from guideforge.visual_utils import dhash,hamming,cover_crop,seed_for,strength_for,gen_size,build_prompt,is_flat,contact_sheet,image_cache_key


def patterned(path: Path,width: int = 512,height: int = 768,inverted: bool = False) -> Path:
    pixels=np.tile(np.linspace(0,255,width,dtype=np.uint8),(height,1))
    if inverted: pixels=255-pixels
    Image.fromarray(np.dstack([pixels]*3)).save(path)
    return path


def test_visual_math(workspace: Any) -> None:
    root,cfg=workspace
    a=patterned(root/'a.png');b=patterned(root/'b.png',inverted=True)
    assert hamming(dhash(a),dhash(a))==0
    assert hamming(dhash(a),dhash(b))==64
    assert cover_crop(Image.new('RGB',(100,50)),30,60).size==(30,60)
    assert seed_for('job','scene')==seed_for('job','scene')!=seed_for('job','scene',1)
    assert strength_for('low',0,cfg.images)==0.8
    assert strength_for('medium',100,cfg.images)==cfg.images.strength_max
    assert gen_size('vertical',cfg.images)==(768,1344)
    assert gen_size('landscape',cfg.images)==(1344,768)
    assert is_flat(Image.new('RGB',(10,10),'black')) and not is_flat(a)
    contact_sheet([a,b],['s1','s2'],root/'sheet.jpg')
    with Image.open(root/'sheet.jpg') as sheet: assert sheet.size==(1080,480)


def test_prompt_builder(workspace: Any) -> None:
    _,cfg=workspace
    scene={'visual':{'source':'map_style','image_prompt':' roads, , water  ,'}}
    prompt,negative=build_prompt(scene,{'image_style':{'look':'','avoid':'logo, ,'}},cfg.images.source_prompt_prefix,'text,  letters')
    assert prompt=='top-down stylized map illustration, clean shapes, roads, water'
    assert negative.startswith('logo, text, letters') and 'plastic skin' in negative
    assert '{{' not in prompt


def test_cache_inputs(workspace: Any) -> None:
    root,_=workspace;ref=patterned(root/'ref.png')
    values=['fake','model','prompt','negative',7,(128,256),0.8,25,ref,'low:0']
    baseline=image_cache_key(*values)
    changes=['other','new','new','new',8,(256,256),0.85,26,None,'low:1']
    for i,value in enumerate(changes):
        changed=values.copy();changed[i]=value
        assert image_cache_key(*changed)!=baseline
    ref.write_bytes(b'changed')
    assert image_cache_key(*values)!=baseline


def test_layers_and_near_white(tmp_path: Path) -> None:
    rgb=np.zeros((200,200,3),dtype=np.uint8)+20;rgb[60:140,60:140]=230
    depth=np.zeros((200,200),dtype=np.uint8);depth[60:140,60:140]=255
    image=tmp_path/'image.png';d=tmp_path/'depth.png'
    Image.fromarray(rgb).save(image);Image.fromarray(depth).save(d)
    layers=extract_layers(image,d,tmp_path/'layers',0.03,0.7)
    assert layers['fg'] and 0.1<layers['fg_area']<0.2
    with Image.open(layers['fg']) as fg:
        assert fg.mode=='RGBA' and np.asarray(fg)[100,100,3]>250 and np.asarray(fg)[0,0,3]==0
    with Image.open(layers['bg']) as bg:
        assert np.asarray(bg)[100,100].mean()<100
    Image.new('L',(200,200),0).save(d)
    assert extract_layers(image,d,tmp_path/'empty',0.03,0.7)['fg'] is None
    depth[:]=255;depth[:15]=0;Image.fromarray(depth).save(d)
    assert extract_layers(image,d,tmp_path/'large',0.03,0.7)['bg'] is None
    assert not (tmp_path/'large/fg.png').exists()
    assert near_white(np.array([[0,10],[20,30]]))[1,1]==255


def test_depth_gradients_and_unavailable(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;path=patterned(root/'image.png',64,64)
    GradientDepth().estimate(path,root/'gradient.png');FakeDepth().estimate(path,root/'radial.png')
    with Image.open(root/'gradient.png') as image:
        assert image.mode=='L' and image.getpixel((20,0))==0 and image.getpixel((20,63))==255
    with Image.open(root/'radial.png') as image:
        assert image.getpixel((32,32))>image.getpixel((0,0))
    monkeypatch.setitem(sys.modules,'transformers',None)
    provider=DepthAnything(config=cfg,root=root)
    provider.estimate(path,root/'fallback.png')
    assert provider.warnings==['depth model unavailable, used gradient depth']


def test_assets_and_background_modes(workspace: Any) -> None:
    root,cfg=workspace;source=patterned(root/'source.png')
    copied=add_background(source,'test.png',root=root)
    with pytest.raises(GuideForgeError,match='already exists'): add_background(source,'test.png',root=root)
    add_background(source,'test.png',force=True,root=root)
    set_background('test.png',root=root)
    assert list_backgrounds(root=root)==[{'file':'test.png','active':True}]
    from guideforge.styles import new_profile
    new_profile('new',root=root);set_background('none','new',root=root)
    assert list_backgrounds('new',root=root)[0]['active'] is False
    assert list_backgrounds(root=root)[0]['active'] is True
    with pytest.raises(GuideForgeError,match='Unknown'):set_background('missing.png',root=root)
    style={'background':{'active':'test.png'}}
    scene={'layout':'text_only','visual':{'source':'key_frame_restyle','key_frame_id':'k1'}}
    assert select_mode(scene,style,cfg.images,root,root)[:2]==('background',copied)
    scene['layout']='full_image'
    assert select_mode(scene,style,cfg.images,root,root)[0]=='generated'
    (root/'frames').mkdir();patterned(root/'frames/key_k1.jpg')
    assert select_mode(scene,style,cfg.images,root,root)[0]=='restyle'
    cfg.images.allow_key_frame_restyle=False
    assert select_mode(scene,style,cfg.images,root,root)[0]=='generated'
    scene['visual']['source']='abstract_background'
    assert select_mode(scene,style,cfg.images,root,root)[0]=='background'
    buffer=StringIO();assert check_assets(Console(file=buffer),root)==0
    assert 'test.png' in buffer.getvalue() and 'WARN' in buffer.getvalue()


def test_music_index_prefix_and_sfx(workspace: Any) -> None:
    root,_=workspace;folder=root/'assets/music';folder.mkdir(parents=True)
    (folder/'energetic_one.mp3').write_bytes(b'one');(folder/'energetic_two.wav').write_bytes(b'two')
    assert music_choice('energetic','job',-22,root)==music_choice('energetic','job',-22,root)
    (folder/'index.json').write_text(json.dumps([{'file':'energetic_one.mp3','moods':['calm']}]),encoding='utf-8')
    assert music_choice('calm','job',-22,root)['file']=='music/energetic_one.mp3'
    assert music_choice('none','job',-22,root) is None and music_choice('tense','job',-22,root) is None
    assert sfx_choice('hit','s1',-10,root) is None
    (root/'assets/sfx').mkdir(parents=True);(root/'assets/sfx/hit.wav').write_bytes(b'hit')
    assert sfx_choice('hit','s1',-10,root)['sha256']==hashlib.sha256(b'hit').hexdigest()


def test_gpu_stage_releases_on_failure(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;job=create_job('https://youtu.be/TESTGPU1234',config=cfg,root=root)
    calls=[]
    import guideforge.core.gpu as gpu
    monkeypatch.setattr(gpu,'release_gpu_memory',lambda:calls.append('release'))
    class Bad(Stage):
        name='bad';order=1;reads=[];uses_gpu=True
        def run(self,ctx: JobContext) -> StageResult:
            calls.append('run');raise ImageError('fail')
    with pytest.raises(ImageError):run_job(job,config=cfg,root=root,stages=[Bad()])
    assert calls==['release','run','release']


def test_registered_releasers(monkeypatch: Any) -> None:
    import guideforge.core.gpu as gpu
    values=[]
    monkeypatch.setattr(gpu,'releasers',lambda:[lambda:values.append(1),lambda:values.append(2)])
    monkeypatch.setitem(sys.modules,'torch',None)
    gpu.release_gpu_memory();assert values==[1,2]


def visual_context(root: Path,cfg: Any,scene: dict,provider: Any) -> JobContext:
    job_dir=root/'data/jobs/test';folder=job_dir/'08_visuals/v1';folder.mkdir(parents=True)
    understand=job_dir/'03_understand/v1';(understand/'frames').mkdir(parents=True)
    reference=patterned(understand/'frames/key_k1.jpg')
    plan=job_dir/'06_scene_plan/v1';plan.mkdir(parents=True)
    (plan/'scene_plan.json').write_text(json.dumps({'scenes':[scene],'music_mood':'tense'}),encoding='utf-8')
    db=connect(root/'data/guideforge.db');migrate(db)
    ctx=JobContext('test',job_dir,cfg,{'visual.json':{}},{'image':provider,'depth':FakeDepth()},db,logging.getLogger('test'))
    ctx.root=root;ctx.directories.update(visuals=folder,understand=understand,scene_plan=plan)
    ctx.results.update(scene_plan=StageResult(files={'json':'scene_plan.json'}),voice=StageResult(data={'duration_ms':6000}))
    return ctx


@pytest.mark.parametrize('never',[False,True])
def test_restyle_attempts_and_cache(workspace: Any,never: bool) -> None:
    root,cfg=workspace
    cfg.images.gen_vertical=(64,96);cfg.video.vertical.width=64;cfg.video.vertical.height=96
    cfg.images.depth=False
    calls=[]
    class Provider:
        def generate(self,prompt: str,out_path: Path,**kwargs: Any) -> Path:
            calls.append(kwargs)
            if kwargs['reference'] and (never or len(calls)<3):
                with Image.open(kwargs['reference']) as image:image.save(out_path)
            else:patterned(out_path,64,96,inverted=True)
            return out_path
    scene={'id':'s1','layout':'full_image','visual':{'source':'key_frame_restyle','key_frame_id':'k1','image_prompt':'container','reference_strength':'low','depth_hint':'flat'},'sfx':'hit'}
    ctx=visual_context(root,cfg,scene,Provider());stage=get_stages()[7]
    try:
        result=stage.run(ctx);raw=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))
        assert len(calls)==(4 if never else 3)
        meta=raw['scenes'][0]
        assert meta['fallback_text_only']==never and meta['attempts']==len(calls)
        assert meta['kind']==('generated' if never else 'restyle')
        assert result.warnings and raw['music'] is None and not raw['sfx']
        stage.run(ctx)
        assert len(calls)==(4 if never else 3)
        raw=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))
        assert raw['scenes'][0]['cached']
    finally:ctx.db.close()


def test_codex_variants() -> None:
    assert 'loose reference' in reference_instruction('low:0')
    assert 'subject and layout' in reference_instruction('medium:0')
    assert 'much more' not in reference_instruction('low:0')
    assert 'much more' in reference_instruction('low:1')


@pytest.fixture
def image_stub(workspace: Any,monkeypatch: Any) -> Any:
    root,cfg=workspace
    monkeypatch.setenv('PATH',str(Path(__file__).parent/'fakes')+os.pathsep+os.environ.get('PATH',''))
    monkeypatch.setenv('GUIDEFORGE_STUB_PYTHON',sys.executable)
    for key in list(os.environ):
        if key.startswith('STUB_CODEX_'):monkeypatch.delenv(key)
    monkeypatch.setenv('STUB_CODEX_RECORD',str(root/'records.jsonl'))
    monkeypatch.setenv('STUB_CODEX_IMAGE','out')
    monkeypatch.setenv('CODEX_HOME',str(root/'codex_home'))
    process_state.cache_clear()
    yield root,cfg,CodexImagegen(config=cfg,root=root,job_dir=root/'data/jobs/job')
    process_state.cache_clear()


@pytest.mark.codex_stub
@pytest.mark.parametrize('destination',['out','generated'])
def test_codex_image_outputs(image_stub: Any,monkeypatch: Any,destination: str) -> None:
    root,cfg,provider=image_stub
    monkeypatch.setenv('STUB_CODEX_IMAGE',destination)
    reference=patterned(root/'ref.png',2000,1200)
    provider.generate('a car',root/'result.png',width=768,height=1344,reference=reference,variant='low:1')
    assert (root/'result.png').exists()
    records=[json.loads(line) for line in (root/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    call=next(r for r in records if r['command']=='exec')
    assert 'workspace-write' in call['argv'] and '-m' not in call['argv']
    assert 'a car' not in call['argv'] and '{{' not in call['stdin']
    assert 'much more' in call['stdin'] and call['images'][0]['width']==1024
    assert not Path(call['cwd']).exists()
    audit=json.loads(next(provider.log_dir.glob('*.json')).read_text(encoding='utf-8'))
    assert audit['called'] and audit['exit_code']==0 and audit['found']


@pytest.mark.codex_stub
@pytest.mark.parametrize('mode,match',[('missing','did not produce'),('flat','flat'),('tiny','undersized')])
def test_codex_image_bad_output(image_stub: Any,monkeypatch: Any,mode: str,match: str) -> None:
    root,_,provider=image_stub;monkeypatch.setenv('STUB_CODEX_IMAGE',mode)
    monkeypatch.setenv('STUB_CODEX_STDERR','last image error')
    with pytest.raises(ImageError,match=match) as error:
        provider.generate('test',root/'bad.png',width=512,height=768)
    assert 'last image error' in str(error.value)
    assert not (root/'bad.png').exists()


@pytest.mark.codex_stub
def test_image_limits_and_daily_quota(image_stub: Any) -> None:
    root,cfg,provider=image_stub;provider.config.images.max_per_video=1
    provider.generate('test',root/'one.png',width=512,height=768)
    with pytest.raises(QuotaExceeded,match='video'):
        provider.generate('test',root/'two.png',width=512,height=768)
    cfg.limits.max_images_per_day=1
    other=CodexImagegen(config=cfg,root=root)
    with pytest.raises(QuotaExceeded,match='image_call'):
        other.generate('test',root/'three.png',width=512,height=768)


@pytest.mark.codex_stub
def test_image_timeout_counts_and_cleans(image_stub: Any,monkeypatch: Any) -> None:
    root,cfg,provider=image_stub;provider.config.images.timeout_sec=1
    monkeypatch.setenv('STUB_CODEX_SLEEP','5')
    with pytest.raises(TransientError):provider.generate('test',root/'timeout.png',width=512,height=768)
    assert json.loads(next(provider.log_dir.glob('*.json')).read_text(encoding='utf-8'))['called']
    assert not list((root/'data/cache/llm_work').iterdir())


def test_script_only_visuals_end_to_end(workspace: Any) -> None:
    root,cfg=workspace;cfg.images.gen_vertical=(64,96);cfg.video.vertical.width=64;cfg.video.vertical.height=96
    script=root/'owner.txt';script.write_text('There is a useful route near the containers. Climb the orange boxes and check the door. Watch the next guide for another route.',encoding='utf-8')
    job=create_job(config=cfg,root=root,script_file=script)
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    manifest=root/'data/jobs'/job/'08_visuals/v1/visuals.json'
    data=json.loads(manifest.read_text(encoding='utf-8'))
    assert data['scenes'] and all(s['kind']=='generated' for s in data['scenes'])
    assert all((manifest.parent/s['image']).exists() for s in data['scenes'])
    assert run_job(job,config=cfg,root=root)=='awaiting_review'


def test_background_mode_skips_generation_and_depth(workspace: Any) -> None:
    root,cfg=workspace;cfg.video.vertical.width=64;cfg.video.vertical.height=96
    add_background(patterned(root/'background.png'),'background.png',root=root)
    class Forbidden:
        def generate(self,*args: Any,**kwargs: Any) -> Path:raise AssertionError('background must not generate')
        def estimate(self,*args: Any,**kwargs: Any) -> Path:raise AssertionError('background must not estimate depth')
    scene={'id':'s1','layout':'text_only','visual':{'source':'abstract_background','image_prompt':'background','reference_strength':'low','depth_hint':'foreground_subject'},'sfx':'none'}
    ctx=visual_context(root,cfg,scene,Forbidden());ctx.providers['depth']=Forbidden()
    ctx.style={'visual.json':{'background':{'active':'background.png'}}}
    try:
        get_stages()[7].run(ctx)
        meta=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))['scenes'][0]
        assert meta['kind']=='background' and meta['depth'] is None and meta['fg'] is None
    finally:ctx.db.close()


def test_real_layers_are_manifested_and_cached(workspace: Any) -> None:
    root,cfg=workspace;cfg.images.gen_vertical=(64,96);cfg.video.vertical.width=64;cfg.video.vertical.height=96
    scene={'id':'s1','layout':'full_image','visual':{'source':'generated_background','image_prompt':'container','reference_strength':'low','depth_hint':'foreground_subject'},'sfx':'none'}
    ctx=visual_context(root,cfg,scene,FakeImage())
    try:
        get_stages()[7].run(ctx)
        meta=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))['scenes'][0]
        assert meta['depth'] and meta['fg'] and meta['bg']
        class Forbidden:
            def estimate(self,*args: Any,**kwargs: Any) -> Path:raise AssertionError('must reuse depth')
        ctx.providers['depth']=Forbidden()
        get_stages()[7].run(ctx)
    finally:ctx.db.close()


def test_gpu_flags() -> None:
    stages={s.name:s for s in get_stages()}
    assert stages['transcribe'].uses_gpu and stages['visuals'].uses_gpu
    assert not stages['script'].uses_gpu and stages['visuals'].reads==['scene_plan','understand','voice','ingest']


@pytest.mark.codex_stub
def test_image_uses_saved_login_and_scrubs_logs(image_stub: Any,monkeypatch: Any) -> None:
    root,cfg,provider=image_stub
    monkeypatch.setenv('CODEX_API_KEY','inherited-secret')
    monkeypatch.setenv('OPENAI_API_KEY','secret-to-scrub')
    provider.generate('secret-to-scrub',root/'scrub.png',width=512,height=768)
    records=[json.loads(line) for line in (root/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert next(r for r in records if r['command']=='exec')['api_key'] is None
    assert not any('secret-to-scrub' in p.read_text(encoding='utf-8') for p in provider.log_dir.iterdir())


@pytest.mark.codex_stub
def test_image_stale_fallback_does_not_count_as_output(image_stub: Any,monkeypatch: Any) -> None:
    root,_,provider=image_stub;folder=root/'codex_home/generated_images';folder.mkdir(parents=True)
    stale=patterned(folder/'old.png');os.utime(stale,(1,1))
    monkeypatch.setenv('STUB_CODEX_IMAGE','missing')
    with pytest.raises(ImageError,match='did not produce'):
        provider.generate('test',root/'result.png',width=512,height=768)


@pytest.mark.codex_stub
def test_image_attempt_cap_survives_new_provider(image_stub: Any,monkeypatch: Any) -> None:
    root,cfg,provider=image_stub;cfg.images.max_per_video=1
    monkeypatch.setenv('STUB_CODEX_IMAGE','missing')
    with pytest.raises(ImageError):provider.generate('test',root/'first.png',width=512,height=768)
    resumed=CodexImagegen(config=cfg,root=root,job_dir=provider.job_dir)
    with pytest.raises(QuotaExceeded,match='video'):
        resumed.generate('test',root/'next.png',width=512,height=768)


def test_diffusers_missing_is_lazy(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.providers.image.diffusers_local import DiffusersLocal
    root,cfg=workspace;monkeypatch.setitem(sys.modules,'diffusers',None)
    provider=DiffusersLocal(config=cfg,root=root)
    with pytest.raises(ImageError,match='requirements-image.txt'):
        provider.generate('test',root/'no.png',width=128,height=128)


def test_diffusers_configuration_flat_retry_and_sizes(workspace: Any,monkeypatch: Any) -> None:
    """No model/torch execution: verify call construction and the one float32 repair."""
    from guideforge.providers.image.diffusers_local import DiffusersLocal
    from types import SimpleNamespace
    root,cfg=workspace;reference=patterned(root/'reference.png',99,111)
    calls=[];flags=[]
    class Generator:
        def __init__(self,**kwargs: Any) -> None:assert kwargs=={'device':'cpu'}
        def manual_seed(self,value: int) -> object:
            assert value==42;return self
    class Pipe:
        def __call__(self,**kwargs: Any) -> Any:
            calls.append(kwargs)
            image=Image.new('RGB',(64,96),'black') if len(calls)==1 else Image.open(reference).copy()
            return SimpleNamespace(images=[image])
    fake=SimpleNamespace(Generator=Generator)
    provider=DiffusersLocal(config=cfg,root=root)
    def pipeline(force_float32: bool = False) -> Any:
        flags.append(force_float32);return Pipe(),Pipe(),fake
    monkeypatch.setattr(provider,'_pipeline',pipeline)
    provider.generate('container',root/'made.png',width=70,height=102,reference=reference,negative='text',seed=42,strength=0.8,steps=10)
    assert flags==[False,True]
    assert calls[0]['image'].size==(64,96) and calls[1]['negative_prompt']=='text'
    assert calls[0]['strength']==0.8 and calls[0]['num_inference_steps']==10


def test_diffusers_oom_retry_is_bounded(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.providers.image.diffusers_local import DiffusersLocal
    from types import SimpleNamespace
    root,cfg=workspace;calls=[]
    class OOM(RuntimeError):pass
    class Generator:
        def __init__(self,**kwargs: Any) -> None:pass
        def manual_seed(self,value: int) -> object:return self
    fake=SimpleNamespace(Generator=Generator,cuda=SimpleNamespace(OutOfMemoryError=OOM))
    monkeypatch.setitem(sys.modules,'torch',fake)
    class Pipe:
        def __call__(self,**kwargs: Any) -> None:
            calls.append(kwargs);raise OOM()
    provider=DiffusersLocal(config=cfg,root=root)
    monkeypatch.setattr(provider,'_pipeline',lambda *args:(Pipe(),Pipe(),fake))
    import guideforge.providers.image.diffusers_local as module
    monkeypatch.setattr(module,'release_gpu_memory',lambda:None)
    with pytest.raises(ImageError,match='lower images.gen_vertical'):
        provider.generate('test',root/'none.png',width=128,height=256)
    assert len(calls)==2 and (calls[1]['width'],calls[1]['height'])==(96,192)


def test_image_cli_reference_wording(workspace: Any,monkeypatch: Any) -> None:
    from types import SimpleNamespace
    import guideforge.image_cli as cli
    root,cfg=workspace;cfg.providers.image='fake';seen=[]
    class Provider:
        def generate(self,*args: Any,**kwargs: Any) -> None:seen.append(kwargs)
    monkeypatch.setattr(cli,'get_provider',lambda *a,**kw:Provider())
    monkeypatch.setattr(cli,'repo_root',lambda:root)
    monkeypatch.setattr(cli,'ensure_data',lambda *a:root/'data')
    monkeypatch.setattr(cli,'release_gpu_memory',lambda:None)
    monkeypatch.setattr(cli,'device_info',lambda:('cpu',0.0))
    args=SimpleNamespace(action='test',prompt='a car',style=None,reference=root/'ref.png',strength=0.8,seed=1)
    assert cli.image_command(args,cfg,Console(file=StringIO()))==0
    assert seen[0]['variant']=='low:0'
