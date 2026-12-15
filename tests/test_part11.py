"""Part 11 engine contracts, offline with explicit media-tool exceptions."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import numpy as np
import pytest
from PIL import Image,ImageDraw,ImageFilter
from guideforge.paths import repo_root
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.db.connection import connect,migrate
from guideforge.errors import GuideForgeError,ImageReferenceError,ImageSafetyError
from guideforge.redo_router import route_feedback,voice_override,audio_override
from guideforge.owner_media import add_media,list_media,set_media_mode,fit_owner_image,fallback_indices,media_fingerprint
from guideforge.style_profiles import profiles,resolve_style
from guideforge.palette import extract_palette,palette_colors
from guideforge.image_references import generate_with_fallback
from guideforge.music import select_music,estimate_tempo
from guideforge.topics import jaccard,record_topic,topic_duplicates,sync_my_channels
from guideforge.providers.base import Candidate


def image(path: Path,size: tuple[int,int] = (120,80)) -> Path:
    pic=Image.new('RGB',size,'#923087');ImageDraw.Draw(pic).rectangle((10,10,35,55),fill='#209050');pic.save(path);return path


def install_profiles(root: Path) -> None:
    shutil.copytree(repo_root()/'style/profiles',root/'style/profiles',dirs_exist_ok=True)


@pytest.mark.parametrize('text,target',[('first line','script'),('slower voice','voice'),('music quieter','audio'),('dark image','visuals'),('on-screen text','scene_plan'),('caption for instagram','packaging'),('make it better','script')])
def test_routing(text: str,target: str) -> None:
    route=route_feedback(text,[{'target':'nonsense'}]);assert route['targets']==[target]


def test_code_steps_and_clamps(workspace: Any) -> None:
    _,cfg=workspace
    assert voice_override('slower higher',{'rate':'+0%','pitch':'+0Hz'},cfg)=={'rate':'-8%','pitch':'+2Hz'}
    assert voice_override('slower lower',{'rate':'-50%','pitch':'-20Hz'},cfg)=={'rate':'-50%','pitch':'-20Hz'}
    assert audio_override('quieter music',{'music_volume_db':-59},cfg)['music_volume_db']==-60
    assert audio_override('different music',{},cfg)['music_reroll']==1


def test_reference_fallback_order_and_single_quota(tmp_path: Path) -> None:
    calls=[]
    def call(**kwargs: Any) -> Path:
        calls.append(kwargs)
        if len(calls)<3:raise ImageReferenceError('unsupported reference')
        return tmp_path/'out.png'
    _,meta=generate_with_fallback(call,reference=tmp_path/'scene.png',style_references=[tmp_path/'style.png'])
    assert [(bool(c['reference']),bool(c['style_references']),c['billable']) for c in calls]==[(True,True,True),(True,False,False),(False,False,False)]
    assert meta['fallback']=='text_only'
    calls.clear()
    def safety(**kwargs: Any) -> Path:calls.append(kwargs);raise ImageSafetyError('safety rejected')
    with pytest.raises(ImageSafetyError):generate_with_fallback(safety,reference=tmp_path/'scene',style_references=[])
    assert len(calls)==1


def test_profiles_precedence_and_snapshot(workspace: Any) -> None:
    root,cfg=workspace;install_profiles(root);cfg.style.default_profile='calm'
    assert {'default','calm','car-guide','update-news'}<={row['name'] for row in profiles(root)}
    assert resolve_style(cfg,root=root,explicit='car-guide',source_style='calm')['name']=='car-guide'
    assert resolve_style(cfg,root=root,source_style='update-news')['name']=='update-news'
    assert resolve_style(cfg,root=root)['name']=='calm'
    assert resolve_style(cfg,root=root,explicit='auto',summary='car location')['name']=='car-guide'
    job=create_job('https://example.test/car',style='car-guide',config=cfg,root=root);cfg.style.default_profile='update-news'
    assert json.loads((root/'data/jobs'/job/'job.json').read_text(encoding='utf-8'))['style_choice']['name']=='car-guide'


def test_invalid_style_pick_falls_back(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;install_profiles(root);cfg.llm.provider='extension';cfg.style.auto_pick=True
    import guideforge.providers.registry as registry
    monkeypatch.setattr(registry,'get_provider',lambda *a,**kw:SimpleNamespace(complete=lambda *a,**kw:SimpleNamespace(json={'profile':'missing','reason':'bad'})))
    result=resolve_style(cfg,root=root,summary='title');assert result['name']=='default' and result['warning']


def test_topic_hash_only_users(workspace: Any) -> None:
    root,cfg=workspace;job=create_job('https://example.test/topic',config=cfg,root=root);run_job(job,config=cfg,root=root)
    path=root/'style/topic.json';topic=json.loads(path.read_text(encoding='utf-8'));topic['packaging_wording']='Use a careful news voice';path.write_text(json.dumps(topic),encoding='utf-8')
    run_job(job,config=cfg,root=root)
    folder=root/'data/jobs'/job
    assert (folder/'03_understand/v2/.done').exists() and (folder/'05_script/v2/.done').exists()
    assert not (folder/'07_voice/v2').exists() and not (folder/'08_visuals/v2').exists()


def test_palette_exact_and_style_images(workspace: Any) -> None:
    root,cfg=workspace;one=root/'one.png';two=root/'two.png';Image.new('RGB',(64,64),'#AA3030').save(one);Image.new('RGB',(64,64),'#3080C0').save(two)
    assert extract_palette([one])==['#AA3030'];assert palette_colors(extract_palette([one,two]))['primary']=='#3080C0'
    from guideforge.stylefrom import style_from_inputs
    result=style_from_inputs('pictures',[one,two],config=cfg,root=root)
    assert result['references']==2 and Path(result['swatch']).exists()
    before=(root/'style/profiles/pictures/visual.json').read_bytes()
    assert not style_from_inputs('pictures',[one],config=cfg,root=root)['changed']
    assert (root/'style/profiles/pictures/visual.json').read_bytes()==before
    with pytest.raises(GuideForgeError):style_from_inputs('too-many',[one]*13,config=cfg,root=root)


def test_media_ownership_fitting_idempotence(workspace: Any) -> None:
    root,cfg=workspace;job=create_job('https://example.test/media',config=cfg,root=root);file=image(root/'owner.png');cfg.media.max_images_per_job=1
    rows=add_media(job,[file],config=cfg,root=root);add_media(job,[file],config=cfg,root=root);assert len(list_media(job,config=cfg,root=root))==1
    with pytest.raises(GuideForgeError):set_media_mode(job,rows[0]['file'],'invalid',config=cfg,root=root)
    with pytest.raises(GuideForgeError):add_media(job,[file],mode='as_is',origin='frame',own=False,config=cfg,root=root)
    add_media(job,[file],mode='restyle',origin='frame',own=False,config=cfg,root=root)
    with pytest.raises(GuideForgeError):set_media_mode(job,rows[0]['file'],'as_is',config=cfg,root=root)
    set_media_mode(job,rows[0]['file'],'as_is',own=True,config=cfg,root=root)
    assert 'explicitly asserted' in (root/'data/jobs'/job/'job.log').read_text(encoding='utf-8')
    assert fit_owner_image(file,root/'fill.png',100,200)['fit']=='blurred_fill'
    assert fit_owner_image(file,root/'cover.png',150,100)['fit']=='cover'
    assert media_fingerprint(root/'data/jobs'/job)[0]['hash']
    assert fallback_indices(3,8)==[0,4,7] and fallback_indices(1,8)==[0] and fallback_indices(9,3)==[0,1,2]


def test_as_is_skips_image_provider_and_quota(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;file=image(root/'owner.png');job=create_job('https://example.test/no-image',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='voice')
    for index in range(1,6):
        separate=root/f'owner{index}.png';shutil.copyfile(file,separate);add_media(job,[separate],scene=index,config=cfg,root=root)
    from guideforge.providers.image.fake import FakeImage
    monkeypatch.setattr(FakeImage,'generate',lambda *a,**kw:pytest.fail('as_is must not call image generation'))
    run_job(job,config=cfg,root=root,up_to='visuals')
    value=json.loads((root/'data/jobs'/job/'08_visuals/v1/visuals.json').read_text(encoding='utf-8'))
    assert all(s['kind']=='as_is' for s in value['scenes'])
    with connect(root/'data/guideforge.db') as db:assert not db.execute("SELECT 1 FROM usage WHERE kind='image_call'").fetchone()


def test_style_refs_avoid_and_cache_key(workspace: Any) -> None:
    root,cfg=workspace;ref=image(root/'ref.png')
    from guideforge.visual_utils import image_cache_key,build_prompt
    params=('fake','','subject','avoid',1,(64,64),None,20)
    assert image_cache_key(*params)!=image_cache_key(*params,style_references=[ref])
    prompt,negative=build_prompt({'visual':{'source':'original','image_prompt':'a specific location'}},{'image_avoid':['do not smooth']},{},'')
    assert 'do not smooth' in negative
    from guideforge.stages.s08_visuals import select_mode
    (root/'assets/backgrounds').mkdir(parents=True);shutil.copyfile(ref,root/'assets/backgrounds/ref.png')
    scene={'layout':'full_image','visual':{'source':'original'}}
    assert select_mode(scene,{'background':{'file':'ref.png','mode':'always'}},cfg.images,root,root)[0]=='background'
    assert select_mode(scene,{'background':{'file':'ref.png','mode':'fallback'}},cfg.images,root,root)[0]=='generated'


def test_music_selection_and_tempo(workspace: Any) -> None:
    root,cfg=workspace;folder=root/'assets/music';folder.mkdir(parents=True);rows=[]
    for index in range(4):
        name=f'energetic_{index}.wav';(folder/name).write_bytes(bytes([index]));rows.append({'file':name,'moods':['energetic'],'energy':'high'})
    (folder/'index.json').write_text(json.dumps(rows),encoding='utf-8');jobs=[create_job(f'https://example.test/music{i}',config=cfg,root=root) for i in range(4)]
    with connect(root/'data/guideforge.db') as db:
        chosen=[select_music(job,'energetic',.8,cfg,root,db)[0]['file'] for job in jobs];assert len(set(chosen))==4
        assert select_music(jobs[-1],'energetic',.8,cfg,root,db)[0]['file']==chosen[-1]
        assert select_music(jobs[0],'energetic',.8,cfg,root,db,override='energetic_3.wav')[0]['file']=='music/energetic_3.wav'
        assert select_music(jobs[0],'energetic',.8,cfg,root,db,override='none')[0] is None
    samples=np.zeros(11025*5);samples[::5512]=1;assert 60<=estimate_tempo(samples)['bpm']<=180


def test_sources_channels_topics_and_guard(workspace: Any) -> None:
    root,cfg=workspace;(root/'config/local_discovery.json').write_text(json.dumps({'profiles':['https://example.test/channel'],'my_channels':['https://example.test/mine']}),encoding='utf-8')
    from guideforge.discovery import sources,set_source_style
    assert sources(root)['profiles'][0]['style']=='auto';set_source_style('profiles',1,'default',root=root)
    result=sync_my_channels(config=cfg,root=root,extractor=lambda url:{'entries':[{'title':'Find rare GTA car location','url':'https://example.test/old'}]});assert result['titles_read']==1
    candidates=[Candidate('https://example.test/same','Find rare GTA car location',10,{})]+[Candidate(f'https://example.test/{i}',f'Unrelated topic number {i}',i,{}) for i in range(10)]
    def complete(*args: Any,**kwargs: Any) -> Any:return SimpleNamespace(json={'duplicates':[{'id':str(i),'matches_title':'known'} for i in range(1,11)]+[{'id':'999','matches_title':'ignored'}]})
    with connect(root/'data/guideforge.db') as db:
        kept,dropped,warnings=topic_duplicates(candidates,db,complete=complete,root=root)
        assert len(kept)==3 and len(dropped)==8 and warnings and kept[-1].score==9
        def fail(*args: Any,**kwargs: Any) -> None:raise ValueError('offline failure')
        kept,_,warnings=topic_duplicates(candidates,db,complete=fail,root=root);assert len(kept)==10 and warnings
    assert jaccard('the rare car location','rare car location')==1


def test_bot_draft_controls(workspace: Any) -> None:
    root,cfg=workspace;install_profiles(root)
    from guideforge.bot.handlers import BotContext,handle_text,handle_callback,handle_upload,database
    from guideforge.bot.messenger import FakeMessenger
    from guideforge.draft_inputs import draft_inputs
    messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1,dry_run=True)
    handle_text(ctx,1,'/new');handle_text(ctx,1,'/style');handle_callback(ctx,1,'style:car-guide')
    file=image(root/'photo.png');handle_upload(ctx,1,file);handle_text(ctx,1,'/media');handle_text(ctx,1,'/media mode 1 restyle');handle_text(ctx,1,'/media scene 1 2');handle_text(ctx,1,'/bg none');handle_text(ctx,1,'/music energetic');handle_text(ctx,1,'/voice owner-picked');handle_text(ctx,1,'/mychannel add https://example.test/mine');handle_text(ctx,1,'/source add https://example.test/channel car-guide')
    with database(ctx) as db:
        data=draft_inputs(db);assert data['media'][0]['mode']=='restyle' and data['media'][0]['scene']=='2';assert data['overrides']=={'bg':'none','music':'energetic','voice':'owner-picked'}
    assert any(event['kind']=='buttons' for event in messenger.events)


def test_cli_flags_and_json_api(workspace: Any) -> None:
    from guideforge.cli import parser
    args=parser().parse_args(['make','https://example.test/source','--voice','chosen','--bg','none','--music','calm','--font-heading','default','--media','image.png'])
    assert args.voice=='chosen' and args.media==[Path('image.png')]
    from guideforge.api import create_job as create,show_job,jobs
    root,cfg=workspace;result=create('https://example.test/api',config=cfg,root=root,overrides={'bg':'none','rate':'-8%'})
    assert show_job(result['job_id'],config=cfg,root=root)['snapshot']['overrides']['bg']=='none';json.dumps(jobs(config=cfg,root=root))


@pytest.mark.needs_ffmpeg
def test_generated_video_frames_and_tone(workspace: Any) -> None:
    root,cfg=workspace
    from guideforge.media import tool
    from guideforge.subprocess_utils import run_command
    from guideforge.video_frames import extract_video_frames
    from guideforge.music import analyze_music
    video=root/'test.mp4';tone=root/'tone.wav'
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','testsrc2=size=320x240:rate=10:duration=4','-c:v','libx264','-pix_fmt','yuv420p',str(video)],timeout=30)
    result=extract_video_frames(video,root/'frames',config=cfg,count=3);assert result['frames'] and Path(result['sheet']).exists()
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','sine=frequency=440:duration=2',str(tone)],timeout=30)
    measured=analyze_music(tone,root=root);assert measured['duration']==pytest.approx(2,abs=.01) and measured['energy'] in {'low','medium','high'}


def test_reference_arguments_reach_codex(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    from guideforge.providers.image.codex_imagegen import CodexImagegen
    provider=CodexImagegen(config=cfg,root=root);calls=[];charged=[]
    monkeypatch.setattr(provider,'executable',lambda:'codex')
    monkeypatch.setattr(provider,'_preflight',lambda *args:None)
    monkeypatch.setattr(provider,'_increment_image',lambda:charged.append(1))
    def run(args: list[str],text: str,timeout: int,work: Path,env: dict) -> Any:
        calls.append((args,text));image(work/'out.png',(600,600));return SimpleNamespace(returncode=0,stdout='',stderr='')
    monkeypatch.setattr(provider,'run_process',run)
    ref=image(root/'scene.png');style=image(root/'style.png')
    provider.generate('A street at noon, wide camera angle',root/'out.png',width=512,height=512,reference=ref,style_references=[style],negative='plastic skin')
    args,text=calls[0];assert args.count('-i')==2 and 'STYLE references only' in text and 'plastic skin' in text and charged==[1]


def test_frame_selection_known_sharpness_luma_deduplication() -> None:
    from guideforge.video_frames import select_frames
    rows=[{'timestamp':0,'score':1,'luma':100,'hash':0},{'timestamp':.5,'score':100,'luma':100,'hash':2**64-1},{'timestamp':1,'score':150,'luma':0,'hash':123},{'timestamp':1.5,'score':110,'luma':100,'hash':int('a'*16,16)}]
    selected=select_frames(rows,2,2);assert [r['timestamp'] for r in selected]==[.5,1.5]


def test_prompt_feedback_and_topic_injection(workspace: Any) -> None:
    root,cfg=workspace
    from guideforge.prompts import render_prompt
    from guideforge.style_profiles import default_topic
    job=root/'job';(job/'redo').mkdir(parents=True);(job/'redo/packaging.txt').write_text('use a useful title',encoding='utf-8')
    ctx=SimpleNamespace(root=root,job_dir=job,style={'topic.json':default_topic()})
    # A minimal editable template isolates the topic/feedback envelope from generation.
    (root/'prompts/packaging.md').write_text('Write a {{video_kind}} package.',encoding='utf-8')
    prompt=render_prompt('packaging',ctx);assert 'GTA guide' in prompt and 'OWNER FEEDBACK (you must apply this):' in prompt and 'use a useful title' in prompt
    ctx.style['topic.json']['video_kind']='GTA car guide';assert 'GTA car guide' in render_prompt('packaging',ctx)
