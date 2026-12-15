"""Part 9 contracts: offline parsers, editing, caches, pins and measured profiles."""
from __future__ import annotations
import json
import shutil
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import pytest
from PIL import Image
from guideforge.config import Audio,load_config
from guideforge.core.hashing import stage_result_hash
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job,current_result,result_token,stage_input_hash
from guideforge.core.registry import get_stages
from guideforge.core.stage import StageResult
from guideforge.errors import GuideForgeError,ValidationFailure
from guideforge.feedback import validate_actions,add_feedback_rule,classify_feedback
from guideforge.fixtures import feedback,style_extract
from guideforge.job_runtime import open_job
from guideforge.motion_vocab import load_vocab
from guideforge.qc import parse_loudness,parse_periods,loudness_severity,duration_severity
from guideforge.redo import apply_actions,patch_scene_plan,redo_job
from guideforge.stylefrom import shot_measurements,palette,clip_style,unique_name,save_profile
from guideforge.versions import list_versions,use_version,unpin,write_patched_version


def complete(workspace: Any) -> tuple[Path,Any,str]:
    root,cfg=workspace;job=create_job('https://www.instagram.com/reel/PART9/',root=root,config=cfg)
    assert run_job(job,root=root,config=cfg)=='awaiting_review'
    return root,cfg,job


def test_part9_defaults(workspace: Any) -> None:
    root,cfg=workspace
    assert cfg.audio.target_lufs==-14 and cfg.qc.auto_gain_fix
    assert cfg.feedback.max_rules==40 and cfg.stylefrom.max_frames==8 and cfg.redo.through=='qc'


def test_mix_graph(tmp_path: Path,monkeypatch: Any) -> None:
    import guideforge.audio_mix as mix
    monkeypatch.setattr(mix,'tool',lambda name:name)
    music=tmp_path/'music.wav';music.write_bytes(b'x');sfx=tmp_path/'sfx.wav';sfx.write_bytes(b'x')
    command=mix.mix_command(tmp_path/'narration.wav',tmp_path/'out.wav',5,Audio(),{'path':str(music),'volume_db':-22},[{'path':str(sfx),'volume_db':-10,'start_ms':1234}])
    graph=command[command.index('-filter_complex')+1]
    for fragment in ['sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400','adelay=1234|1234','loudnorm=I=-14','TP=-1.5:LRA=11','afade=t=in:st=0:d=0.5','afade=t=out:st=3.8:d=1.2','normalize=0','pan=stereo|c0=c0|c1=c0']:
        assert fragment in graph
    assert '-stream_loop' in command and 'pcm_s16le' in command


def test_diagnostic_parsers() -> None:
    text='Summary:\n Integrated loudness:\n I: -20.0 LUFS\n True peak:\n Peak: -3.0 dBFS\nSummary:\nIntegrated loudness:\n I: -14.2 LUFS\nTrue peak:\n Peak: -1.8 dBFS'
    assert parse_loudness(text)=={'integrated_lufs':-14.2,'true_peak_db':-1.8}
    for kind,text in [('silence','silence_start: 1.2\nsilence_end: 2.5'),('black','black_start:1.2 black_end:2.5'),('freeze','lavfi.freezedetect.freeze_start: 1.2\nlavfi.freezedetect.freeze_end: 2.5')]:
        assert parse_periods(text,kind)==[{'start':1.2,'end':2.5}]
    assert parse_periods('silence_start: 1','silence')==[{'start':1.0}]
    with pytest.raises(ValueError):parse_loudness('no summary')
    assert [loudness_severity(value,-14,2,4) for value in [-14,-16,-17,-19]]==['ok','ok','warn','error']
    assert [duration_severity(value) for value in [.1,.2,.26]]==['ok','warn','error']


def test_hash_pin_patch_and_manual_edit(workspace: Any) -> None:
    root,cfg,job=complete(workspace)
    with open_job(job,root=root,config=cfg) as ctx:
        path=ctx.stage_dir('script');old=stage_result_hash(path);script=json.loads((path/'script.json').read_text(encoding='utf-8'))
        # A title edit is valid, while changing words could invalidate ownership checks.
        script['title_idea']='A clearer route title';(path/'script.json').write_text(json.dumps(script),encoding='utf-8')
        assert stage_result_hash(path)!=old
    run_job(job,root=root,config=cfg)
    versions=list_versions(job,root=root,config=cfg)
    assert max(v['version'] for v in versions if v['stage']=='script')==1
    assert max(v['version'] for v in versions if v['stage']=='scene_plan')==2
    stale=use_version(job,'scene_plan',1,root=root,config=cfg);assert 'voice' in stale
    with open_job(job,root=root,config=cfg) as ctx:assert ctx.stage_dir('scene_plan').name=='v1'
    unpin(job,'scene_plan',root=root,config=cfg)
    with open_job(job,root=root,config=cfg) as ctx:
        assert ctx.stage_dir('scene_plan').name=='v2'
        previous=ctx.previous('scene_plan');files={relative:ctx.stage_dir('scene_plan')/relative for relative in previous.files.values()}
        folder=write_patched_version(job,'scene_plan',previous,files,'manual test patch',root=root,config=cfg)
    assert json.loads((folder/'result.json').read_text(encoding='utf-8'))['patched']
    run_job(job,root=root,config=cfg)
    assert max(v['version'] for v in list_versions(job,root=root,config=cfg) if v['stage']=='scene_plan')==3


@pytest.mark.parametrize('mutation',[lambda d:d['actions'][0].update(scene_id='bad'),lambda d:d['actions'][0].update(instruction=''),lambda d:d['actions'][0].update(voice_rate='slow'),lambda d:d['actions'][0].update(voice_name='bad'),lambda d:d.update(suggested_rules=['x']*6),lambda d:d['actions'][0].update(target='scene',scene_id='missing')])
def test_feedback_validation(workspace: Any,mutation: Any) -> None:
    root,cfg=workspace;data=feedback();assert not validate_actions(data,{'scene_1'},cfg)
    mutation(data);assert validate_actions(data,{'scene_1'},cfg)


def test_feedback_repair(workspace: Any) -> None:
    root,cfg,job=complete(workspace)
    with open_job(job,root=root,config=cfg) as ctx:
        ctx.config.llm.provider='stub';calls=[]
        def complete_call(task: str,prompt: str,**kwargs: Any) -> Any:
            calls.append(prompt);return SimpleNamespace(json={} if len(calls)==1 else feedback())
        ctx.complete=complete_call
        assert classify_feedback(ctx,'shorter hook')['actions'][0]['target']=='script' and len(calls)==2


def test_scene_patch_and_selective_redo(workspace: Any) -> None:
    root,cfg,job=complete(workspace)
    with open_job(job,root=root,config=cfg) as ctx:before=json.loads((ctx.stage_dir('scene_plan')/'scene_plan.json').read_text(encoding='utf-8'))
    folder=patch_scene_plan(job,'scene_1','Change the camera',root=root,config=cfg)
    after=json.loads((folder/'scene_plan.json').read_text(encoding='utf-8'))
    assert before['scenes'][1:]==after['scenes'][1:]
    assert before['scenes'][0]['camera']!=after['scenes'][0]['camera']
    result=redo_job(job,'scene',scene_id='scene_1',feedback='Change the camera again',root=root,config=cfg)
    assert not result['error'] and all(not s.startswith('voice ') for s in result['versions_created'])
    result=redo_job(job,'scene',scene_id='scene_1',reroll=True,root=root,config=cfg)
    with open_job(job,root=root,config=cfg) as ctx:
        assert json.loads((ctx.job_dir/'rerolls.json').read_text(encoding='utf-8'))=={'scene_1':1}
        history=[json.loads(line) for line in (ctx.job_dir/'redo/history.jsonl').read_text(encoding='utf-8').splitlines()]
        assert len(history)==2 and history[-1]['source']=='cli'
        visuals=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))
        assert not visuals['scenes'][0]['cached'] and all(s['cached'] for s in visuals['scenes'][1:])


def test_override_and_feedback_hashes(workspace: Any) -> None:
    root,cfg,job=complete(workspace)
    with open_job(job,root=root,config=cfg) as ctx:
        stages={s.name:s for s in get_stages()};tokens={}
        for stage in get_stages():
            found=current_result(ctx.db,job,stage,ctx.job_dir)
            if found:tokens[stage.name]=result_token(*found)
        for name,relative in [('voice','voice_override.json'),('visuals','rerolls.json'),('script','redo/script.txt'),('scene_plan','redo/scene_plan.txt')]:
            before=stage_input_hash(stages[name],ctx,tokens);path=ctx.job_dir/relative;path.parent.mkdir(exist_ok=True);path.write_text('{}' if relative.endswith('.json') else 'Owner feedback',encoding='utf-8')
            assert stage_input_hash(stages[name],ctx,tokens)!=before
    result=redo_job(job,'voice',rate='-10%',root=root,config=cfg)
    assert 'voice' in result['changed'] and not result['error']


def test_remember(workspace: Any) -> None:
    root,cfg=workspace;cfg.feedback.max_rules=1
    (root/'style/feedback_rules.md').write_text('# Feedback rules\n\n',encoding='utf-8')
    assert 'Remembered' in add_feedback_rule(None,'  Keep hooks short. ',root=root,config=cfg)
    assert 'already' in add_feedback_rule(None,'KEEP HOOKS SHORT.',root=root,config=cfg)
    assert 'Delete old' in add_feedback_rule(None,'Another rule',root=root,config=cfg)
    with pytest.raises(GuideForgeError):add_feedback_rule(None,'x'*201,root=root,config=cfg)
    with pytest.raises(GuideForgeError):add_feedback_rule(None,' ',root=root,config=cfg)


def test_style_measurements_palette_clipping_and_profile(workspace: Any) -> None:
    root,cfg=workspace;m=shot_measurements([2,4,4,15],10)
    assert m['average_shot_seconds']==pytest.approx(10/3) and m['median_shot_seconds']==2 and m['cuts_per_minute']==12
    image=root/'red.png';Image.new('RGB',(10,10),(255,0,0)).save(image);assert palette([image])==['#FF0000']
    original={p:p.read_bytes() for p in (root/'style').iterdir() if p.is_file()};defaults=json.loads((root/'style/visual.json').read_text(encoding='utf-8'));vocab=load_vocab(root);data=style_extract(defaults,vocab)
    data['visual']['colors']['primary']='bad';data['visual']['captions'].update(style='bad',position='bad',max_words_on_screen=100);data['visual']['camera'].update(default_move='bad',intensity=5);data['visual']['transitions'].update(default='bad',duration_frames=-9);data['voice_rate']='-999%'
    clipped=clip_style(data,defaults,vocab)
    assert clipped['visual']['colors']['primary']==defaults['colors']['primary'] and clipped['visual']['captions']['max_words_on_screen']==6
    assert clipped['visual']['camera']['intensity']==1 and clipped['visual']['transitions']['duration_frames']==0 and clipped['rate']=='-30%'
    data['voice_rate']='fast';assert clip_style(data,defaults,vocab)['rate']==''
    folder=save_profile(data,m,root=root,name='try/out');assert folder.name=='try-out'
    assert unique_name(folder.parent,'try/out')=='try-out-2'
    assert unique_name(folder.parent,'default')=='default-2'
    report=(folder/'STYLEFROM_REPORT.md').read_text(encoding='utf-8')
    assert 'particles' in report and 'split_screen' in report and 'docs/MOTION.md' in report and 'no footage, text or audio' in report
    assert all(p.read_bytes()==content for p,content in original.items())
    assert json.loads((folder/'visual.json').read_text(encoding='utf-8'))['fonts']==defaults['fonts']


def test_video_cache_skips_renderer(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.stages import s09_render as render
    from guideforge.render import RenderRun
    root,cfg=workspace;folder=root/'data/jobs/test/09_render/v1';folder.mkdir(parents=True);manifest=folder/'render_manifest.json';manifest.write_text('{}',encoding='utf-8')
    ctx=SimpleNamespace(root=root,job_dir=folder.parent.parent,render_scale=1,config=cfg,report_progress=lambda text:None)
    calls=[]
    def render_video(path: Path,public: Path,output: Path,**kwargs: Any) -> Any:
        calls.append(output);output.write_bytes(b'valid-video-fixture');return RenderRun('stub',1,[])
    monkeypatch.setattr(render,'render_video',render_video)
    assert not render.render_cached(ctx,manifest,folder/'public',folder/'video.mp4')[1]
    assert render.render_cached(ctx,manifest,folder/'public',folder/'copy.mp4')[1]
    assert len(calls)==1 and (folder/'copy.mp4').read_bytes()==b'valid-video-fixture'


def test_qc_failure_stops_before_review(workspace: Any) -> None:
    root,cfg=workspace;job=create_job('https://www.instagram.com/reel/QCFAIL/',root=root,config=cfg);stages=get_stages()
    stages[9].run=lambda ctx:StageResult(data={'status':'fail','checks':[{'severity':'error','message':'Wrong video dimensions'}]})
    with pytest.raises(GuideForgeError,match='Wrong video dimensions'):run_job(job,stages=stages,root=root,config=cfg)
    with open_job(job,root=root,config=cfg) as ctx:
        row=ctx.db.execute('SELECT status,error FROM jobs WHERE id=?',(job,)).fetchone();assert row['status']=='failed' and row['error']=='Wrong video dimensions'
        assert 'review_gate' not in ctx.results


def test_scene_patch_repair_and_failure(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.redo as module
    root,cfg,job=complete(workspace);calls=[]
    # Keep open_job's provider construction offline, then replace only this draft boundary.
    from contextlib import contextmanager
    original=module.open_job
    @contextmanager
    def context(*args: Any,**kwargs: Any) -> Any:
        with original(*args,**kwargs) as ctx:
            ctx.config.llm.provider='stub'
            plan=json.loads((ctx.stage_dir('scene_plan')/'scene_plan.json').read_text(encoding='utf-8'))
            from guideforge.scene_checks import scene_payload
            good=scene_payload(plan)['scenes'][0]
            def complete_call(task: str,prompt: str,**options: Any) -> Any:
                calls.append(prompt);bad=deepcopy(good);bad['id']='wrong';bad['beat_ids']=['wrong'];bad['camera']['move']='unsupported'
                return SimpleNamespace(json=bad if len(calls)==1 else good)
            ctx.complete=complete_call;yield ctx
    monkeypatch.setattr(module,'open_job',context)
    patch_scene_plan(job,'scene_1','Keep the facts',root=root,config=cfg);assert len(calls)==2
    @contextmanager
    def broken(*args: Any,**kwargs: Any) -> Any:
        with context(*args,**kwargs) as ctx:
            ctx.complete=lambda *a,**k:SimpleNamespace(json={});yield ctx
    monkeypatch.setattr(module,'open_job',broken)
    with pytest.raises(ValidationFailure):patch_scene_plan(job,'scene_1','Invalid twice',root=root,config=cfg)


def test_apply_order_and_previous_feedback(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.redo as module
    root,cfg,job=complete(workspace);calls=[]
    monkeypatch.setattr(module,'run_job',lambda job,stage,**kwargs:calls.append((stage,kwargs)))
    actions=[{'target':target,'scene_id':'scene_1' if target=='scene' else '','instruction':'Change '+target,'voice_name':'','voice_rate':'-10%' if target=='voice' else ''} for target in ['scene','voice','script']]
    result=apply_actions(job,{'actions':actions,'suggested_rules':[]},'mixed feedback',root=root,config=cfg)
    assert calls[0][0]=='script' and result['notes']
    apply_actions(job,{'actions':actions,'suggested_rules':[]},'second feedback',root=root,config=cfg)
    with open_job(job,root=root,config=cfg) as ctx:
        assert 'Change scene' in (ctx.job_dir/'redo/scene_plan.txt').read_text(encoding='utf-8')
        lines=(ctx.job_dir/'redo/history.jsonl').read_text(encoding='utf-8').splitlines();assert json.loads(lines[-1])['previous_feedback']['script']=='Change script\n'


@pytest.mark.needs_ffmpeg
def test_real_mix_qc_covers_and_auto_fix(workspace: Any,monkeypatch: Any) -> None:
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):pytest.skip('ffmpeg and ffprobe are optional test tools')
    from test_part7 import render_context
    from guideforge.audio_mix import build_mix,mux_final
    from guideforge.media import tool
    from guideforge.subprocess_utils import run_command
    import guideforge.qc as qc
    root,cfg=workspace;cfg.video.vertical.width=320;cfg.video.vertical.height=480;cfg.providers.tts='stub'
    ctx=render_context(root,cfg);folder=ctx.stage_dir('render');ctx.directories['qc']=folder.parent.parent/'10_qc/v1';ctx.stage_dir('qc').mkdir(parents=True)
    timeline_path=ctx.stage_dir('voice')/'timeline.json';timeline=json.loads(timeline_path.read_text(encoding='utf-8'));timeline['duration_ms']=3000;timeline['scenes'][-1]['end_ms']=3000;timeline_path.write_text(json.dumps(timeline),encoding='utf-8')
    ctx.results['voice']=StageResult(files={'audio':'narration.wav','words':'words.json','timeline':'timeline.json'})
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','sine=frequency=440:duration=3','-ac','1','-ar','48000',str(ctx.stage_dir('voice')/'narration.wav')],timeout=60)
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','testsrc2=size=320x480:rate=30:duration=3','-c:v','libx264','-pix_fmt','yuv420p',str(folder/'video_noaudio.mp4')],timeout=60)
    (folder/'render_manifest.json').write_text(json.dumps({'fps':30,'scenes':[{'text_stack':[{'appear_f':2}]}]}),encoding='utf-8')
    ctx.results['render']=StageResult(files={'video':'final.mp4','manifest':'render_manifest.json'});ctx.results['visuals'].warnings=['A deliberate fixture fallback']
    music=root/'assets/music/theme.wav';music.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ctx.stage_dir('voice')/'narration.wav',music)
    effect=root/'assets/sfx/whoosh.wav';effect.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(music,effect)
    visual_file=ctx.stage_dir('visuals')/'visuals.json';visual=json.loads(visual_file.read_text(encoding='utf-8'))
    visual['music']={'file':'music/theme.wav','volume_db':-22};visual['sfx']=[{'scene_id':'s2','file':'sfx/whoosh.wav','volume_db':-10}]
    visual_file.write_text(json.dumps(visual),encoding='utf-8')
    build_mix(ctx);mux_final(folder,cfg.audio)
    measurements=iter([{'integrated_lufs':-19,'true_peak_db':-5},{'integrated_lufs':-14,'true_peak_db':-1.5}]);monkeypatch.setattr(qc,'measure_loudness',lambda path:next(measurements))
    try:
        result=qc.run_checks(ctx);assert result.data['status']=='warn'
        loudness=next(c for c in result.data['checks'] if c['name']=='loudness');assert loudness['values']['auto_gain_fix']
        assert len(list((ctx.stage_dir('qc')/'covers').glob('*.jpg')))==3
        assert len(list((ctx.stage_dir('qc')/'review_frames').glob('*.jpg')))==8
        assert (ctx.stage_dir('qc')/'review_sheet.jpg').is_file()
        with Image.open(ctx.stage_dir('qc')/'review_frames/frame_01.jpg') as image:assert image.width==540
    finally:ctx.db.close()


def test_fake_stylefrom_and_cleanup(workspace: Any) -> None:
    from guideforge.stylefrom import stylefrom
    from guideforge.cleanup import cleanup_candidates
    from guideforge.db.connection import connect,migrate
    from datetime import datetime,timedelta,timezone
    import os
    root,cfg=workspace
    folder=stylefrom('https://www.instagram.com/reel/STYLEFAKE/',name='fake-style',root=root,config=cfg)
    assert (folder/'STYLEFROM_REPORT.md').is_file()
    db=connect(root/'data/guideforge.db');migrate(db)
    try:
        cache=next((root/'data/cache/stylefrom').iterdir());old=(datetime.now(timezone.utc)-timedelta(days=10)).timestamp();os.utime(cache,(old,old))
        assert cache in cleanup_candidates(root/'data',db,7)
    finally:db.close()


@pytest.mark.codex_stub
def test_feedback_through_codex_stub(workspace: Any,monkeypatch: Any) -> None:
    import os
    import sys
    from guideforge.providers.llm.codex_cli import CodexCLI,process_state
    root,cfg,job=complete(workspace);fakes=Path(__file__).parent/'fakes'
    monkeypatch.setenv('PATH',str(fakes)+os.pathsep+os.environ.get('PATH',''));monkeypatch.setenv('GUIDEFORGE_STUB_PYTHON',sys.executable);monkeypatch.setenv('STUB_CODEX_RECORD',str(root/'codex-record.jsonl'))
    invalid=feedback();invalid['actions'][0]['voice_rate']='bad'
    monkeypatch.setenv('STUB_CODEX_RESPONSES',json.dumps([json.dumps(invalid),json.dumps(feedback())]));process_state.cache_clear()
    try:
        with open_job(job,root=root,config=cfg) as ctx:
            ctx.config.llm.provider='codex_cli';ctx.providers['llm']=CodexCLI(config=ctx.config,root=root,job_dir=ctx.job_dir)
            assert classify_feedback(ctx,'A shorter hook')['actions'][0]['target']=='script'
        records=[json.loads(line) for line in (root/'codex-record.jsonl').read_text(encoding='utf-8').splitlines()];assert len([r for r in records if r['command']=='exec'])==2
    finally:process_state.cache_clear()


def test_feedback_failure_history(workspace: Any,monkeypatch: Any) -> None:
    import guideforge.redo as module
    root,cfg,job=complete(workspace)
    def fail(*args: Any,**kwargs: Any) -> None:raise ValidationFailure(['Bad feedback twice'])
    monkeypatch.setattr(module,'classify_feedback',fail)
    result=module.apply_feedback(job,'unusable feedback',root=root,config=cfg)
    assert result['routing']['guessed'] and any('Classifier unavailable' in n for n in result['notes'])
    with open_job(job,root=root,config=cfg) as ctx:
        history=json.loads((ctx.job_dir/'redo/history.jsonl').read_text(encoding='utf-8').splitlines()[-1]);assert history['text']=='unusable feedback' and history['actions'][0]['target']=='script'
