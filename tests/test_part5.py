from __future__ import annotations
import json
import struct
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import pytest
from guideforge.align import expand_pronunciation,normalize_token,align_words,to_script_words,match_coverage
from guideforge.config import load_config
from guideforge.core.hashing import load_style
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.db.connection import connect
from guideforge.errors import ConfigError,GuideForgeError,TTSError,TransientError,ValidationFailure
from guideforge.inputs import add_notes,set_owner_script,add_owner_file
from guideforge.owner_checks import check_owner_script,format_owner_fake
from guideforge.pcm import trim_silence,write_wave,read_wave,silence,concatenate,scene_timeline,duration_ms
from guideforge.providers.base import Word,Transcript
from guideforge.providers.tts.edge_tts import collect_chunks,map_tts_error,split_text,EdgeTTS
from guideforge.providers.tts.fake import FakeTTS
from guideforge.providers.transcribe.fake import FakeTranscriber
from guideforge.styles import new_profile,set_voice,list_profiles

OWNER='There may be a useful route beside these containers. You start near the water and climb carefully toward the orange doors. Check your position before moving forward. Keep your approach calm and deliberate. Next time, explore another route with me.'


def owner_file(root: Path) -> Path:
    path=root/'owner.txt';path.write_text(OWNER,encoding='utf-8');return path


def test_profile_fallback_hash_and_unknown(workspace: Any) -> None:
    root,_=workspace
    folder=root/'style/profiles/calm';folder.mkdir(parents=True)
    (folder/'voice.json').write_text('{"voice":"a test voice"}',encoding='utf-8')
    style,first=load_style(root/'style','calm')
    assert style['voice.json']['voice']=='a test voice'
    assert style['visual.json']==load_style(root/'style')[0]['visual.json']
    (root/'style/voice.json').write_text('{"voice":"unused"}',encoding='utf-8')
    assert load_style(root/'style','calm')[1]==first
    other=root/'style/profiles/other';other.mkdir();(other/'voice.json').write_text('{}',encoding='utf-8')
    assert load_style(root/'style','calm')[1]==first
    (folder/'voice.json').write_text('{"voice":"changed"}',encoding='utf-8')
    assert load_style(root/'style','calm')[1]!=first
    with pytest.raises(ConfigError,match='Available: default, calm, other'):load_style(root/'style','unknown')


def test_style_copy_and_voice(workspace: Any) -> None:
    root,_=workspace
    path=new_profile('calm',root=root)
    assert (path/'voice.json').is_file() and not (path/'profiles').exists()
    set_voice('test-voice','calm',root=root)
    assert load_style(root/'style','calm')[0]['voice.json']['voice']=='test-voice'
    assert load_style(root/'style')[0]['voice.json']['voice']==''
    assert set(list_profiles(root))=={'default','calm'}


def test_inputs_limits_newlines_and_files(workspace: Any) -> None:
    root,cfg=workspace
    job=create_job('https://example.test/inputs',config=cfg,root=root)
    path=add_notes(job,'first\r\nsecond\rthird',config=cfg,root=root)
    assert path.read_bytes()==b'first\nsecond\nthird'
    add_notes(job,'last',append=True,config=cfg,root=root)
    assert path.read_text(encoding='utf-8').endswith('third\nlast')
    with pytest.raises(GuideForgeError,match='4000'):add_notes(job,'x'*4001,config=cfg,root=root)
    source=root/'script.txt';source.write_bytes(b'first\r\nsecond')
    target=set_owner_script(job,source,config=cfg,root=root)
    assert target.read_bytes()==b'first\nsecond'
    source.write_text('x'*6001,encoding='utf-8')
    with pytest.raises(GuideForgeError,match='6000'):set_owner_script(job,source,config=cfg,root=root)
    source.write_bytes(b'\x00\x01')
    for i in range(10):
        extra=root/f'ref{i}.bin';extra.write_bytes(source.read_bytes())
        assert add_owner_file(job,extra,config=cfg,root=root).read_bytes()==b'\x00\x01'
    with pytest.raises(GuideForgeError,match='10'):add_owner_file(job,source,config=cfg,root=root)
    large=root/'large.bin';large.write_bytes(bytes(2*1024*1024+1))
    with pytest.raises(GuideForgeError,match='2 MB'):add_owner_file(job,large,config=cfg,root=root)
    metadata=json.loads((root/'data/jobs'/job/'job.json').read_text(encoding='utf-8'))
    assert len(metadata['owner_files'])==10


def test_owner_validation(workspace: Any) -> None:
    _,cfg=workspace
    data=format_owner_fake(OWNER,cfg.script.max_hook_words)
    problems,warnings=check_owner_script(data,OWNER,cfg)
    assert not problems and warnings
    assert all(not beat['claim_ids'] for beat in data['beats'])
    changed=deepcopy(data)
    for beat in changed['beats']:beat['text']='Completely different wording invents another unrelated story.';beat['emphasis_words']=[]
    assert any('85 percent' in p for p in check_owner_script(changed,OWNER,cfg)[0])
    cfg.video.max_seconds=1
    assert any('video.max_seconds' in p and 'words' in p for p in check_owner_script(data,OWNER,cfg)[0])


def test_owner_short_form(workspace: Any) -> None:
    _,cfg=workspace
    owner='Explore the useful route beside these orange containers.'
    data=format_owner_fake(owner,cfg.script.max_hook_words)
    assert [b['kind'] for b in data['beats']]==['hook']
    assert not check_owner_script(data,owner,cfg)[0]


def test_script_only_and_input_invalidation(workspace: Any) -> None:
    root,cfg=workspace
    script=owner_file(root)
    job=create_job(config=cfg,root=root,script_file=script,notes='calm tone')
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    folder=root/'data/jobs'/job
    with closing(connect(root/'data/guideforge.db')) as db:
        key=db.execute('SELECT source_key FROM jobs WHERE id=?',(job,)).fetchone()[0]
        assert key.startswith('script:') and len(key)==23
        assert [r[0] for r in db.execute("SELECT status FROM job_stages WHERE job_id=? AND stage IN ('ingest','transcribe','understand','research_factcheck') ORDER BY stage",(job,))].count('skipped')==4
    assert json.loads((folder/'05_script/v1/script.json').read_text(encoding='utf-8'))['mode']=='owner_script'
    assert (folder/'07_voice/v1/narration.wav').is_file()
    plan=json.loads((folder/'06_scene_plan/v1/scene_plan.json').read_text(encoding='utf-8'))
    assert all(s['visual']['source']!='key_frame_restyle' for s in plan['scenes'])
    add_notes(job,'gentle',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='voice')
    assert (folder/'05_script/v2/.done').exists() and (folder/'06_scene_plan/v2/.done').exists()
    assert not any((folder/f'{i:02}_{name}/v2').exists() for i,name in enumerate(['ingest','transcribe','understand','research_factcheck'],1))
    script.write_text(OWNER.replace('calm','steady'),encoding='utf-8')
    set_owner_script(job,script,config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='scene_plan')
    assert (folder/'05_script/v3/.done').exists() and (folder/'06_scene_plan/v3/.done').exists()
    with pytest.raises(GuideForgeError,match='needs --script-file'):create_job(config=cfg,root=root)


def test_owner_bypasses_only_claim_count(workspace: Any) -> None:
    root,cfg=workspace
    cfg.factcheck.min_usable_claims=99
    job=create_job('https://example.test/owner-video',script_file=owner_file(root),config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,up_to='script')=='queued'
    assert (root/'data/jobs'/job/'04_research_factcheck/v1/factcheck.md').is_file()


def test_pronunciation_mapping() -> None:
    text,expected=expand_pronunciation('Play GTA 6 fast, earn RP.',{'GTA':'G T A','GTA 6':'G T A six','RP':'R P'})
    assert text=='Play G T A six fast, earn R P.'
    assert expected==[('Play',0),('G',1),('T',1),('A',1),('six',2),('fast,',3),('earn',4),('R',5),('P.',5)]
    assert expand_pronunciation('gta GTAish GTA',{'GTA':'G T A'})[0]=='gta GTAish G T A'
    assert normalize_token("Don't,")=='dont'


@pytest.mark.parametrize('source,timed',[
 ('fast, fast go',[Word('fast',0,100),Word('fast',100,200),Word('go',200,300)]),
 ("don't stop now",[Word("don't",0,100),Word('now',200,300)]),
 ('get 500 now',[Word('get',0,100),Word('extra',100,150),Word('500',150,200),Word('now',200,300)]),
 ('one two three',[]),
])
def test_align_cases(source: str,timed: list[Word]) -> None:
    original=source.split();expected=[(word,i) for i,word in enumerate(original)]
    tokens=align_words(expected,timed,duration_ms=400)
    result=to_script_words(expected,tokens,original)
    assert [word['word'] for word in result]==original
    assert all(0<=word['start_ms']<word['end_ms']<=400 for word in result)
    assert all(a['end_ms']<=b['start_ms'] for a,b in zip(result,result[1:]))


def test_expansion_collapses_to_caption_words() -> None:
    spoken,expected=expand_pronunciation('GTA wins',{'GTA':'G T A'})
    timed=[Word(word,i*100,(i+1)*100) for i,word in enumerate(spoken.split())]
    result=to_script_words(expected,align_words(expected,timed,duration_ms=400),['GTA','wins'])
    assert result[0]=={'word':'GTA','start_ms':0,'end_ms':300}


def test_trim_concat_and_timeline() -> None:
    samples=[0]*100+[1000]*100+[0]*100
    trimmed,removed=trim_silence(samples,1000)
    assert removed==60 and len(trimmed)==180
    assert trim_silence([0]*300,1000)==([0]*300,0)
    output,beats,gaps=concatenate([('hook',silence(2000,1000)),('tip',silence(2000,1000))],1000,300,250,700,'hook')
    assert beats==[{'id':'hook','start_ms':300,'end_ms':2300},{'id':'tip','start_ms':2425,'end_ms':4425}]
    assert duration_ms(output,1000)==5125 and gaps['tip']==125
    timeline,warnings=scene_timeline([{'id':'a','beat_ids':['hook']},{'id':'b','beat_ids':['tip']}],beats,gaps,5125,1.5)
    assert not warnings and timeline[0]['start_ms']==0 and timeline[-1]['end_ms']==5125
    assert timeline[0]['end_ms']==timeline[1]['start_ms']
    tiny=[{'id':'hook','start_ms':0,'end_ms':1200},{'id':'tip','start_ms':1200,'end_ms':4000}]
    fixed,warnings=scene_timeline([{'id':'a','beat_ids':['hook']},{'id':'b','beat_ids':['tip']}],tiny,{'hook':0,'tip':0},4000,1.5)
    assert fixed[0]['end_ms']==1500 and warnings
    with pytest.raises(ValidationFailure):scene_timeline([{'id':'a','beat_ids':['hook']}],[{'id':'hook','start_ms':0,'end_ms':500}],{'hook':0},500,1.5)


def test_edge_chunks_split_and_errors() -> None:
    audio,words=collect_chunks([{'type':'audio','data':b'mp3'},{'type':'WordBoundary','text':'word','offset':1234567,'duration':765432}])
    assert audio==b'mp3' and words==[Word('word',123,200)]
    assert all(len(chunk)<=2000 for chunk in split_text('a '*2200))
    assert isinstance(map_tts_error(TimeoutError('network')),TransientError)
    error=map_tts_error(RuntimeError('403 handshake'))
    assert isinstance(error,TTSError) and 'clock is correct' in str(error) and 'pip install -U edge-tts' in str(error)


def test_edge_adapter_without_network(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    import guideforge.providers.tts.edge_tts as module
    async def stream(*args: Any,**kwargs: Any) -> Any:
        return b'pretend mp3',[Word('hello',0,500)]
    def convert(args: list[str],**kwargs: Any) -> None:
        write_wave(Path(args[-1]),silence(1000,cfg.tts.sample_rate),cfg.tts.sample_rate)
    monkeypatch.setattr(module,'stream_audio',stream)
    monkeypatch.setattr(module,'run_command',convert)
    monkeypatch.setattr(module,'tool',lambda _: 'fake-ffmpeg')
    result=EdgeTTS(config=cfg).synthesize('hello',root/'out.wav',voice='test',rate='+0%',pitch='+0Hz')
    assert result.duration_ms==1000 and read_wave(result.audio_path)[1]==48000
    assert not list(root.glob('edge_*'))


def test_beat_cache_and_single_edit(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;calls=[]
    original=FakeTTS.synthesize
    def synth(self: Any,text: str,*args: Any,**kwargs: Any) -> Any:
        calls.append(text);return original(self,text,*args,**kwargs)
    monkeypatch.setattr(FakeTTS,'synthesize',synth)
    job=create_job('https://example.test/cached-beats',config=cfg,root=root)
    run_job(job,config=cfg,root=root)
    assert len(calls)==5
    add_notes(job,'new owner note',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='voice')
    folder=root/'data/jobs'/job
    assert len(calls)==5 and json.loads((folder/'07_voice/v2/voice.json').read_text(encoding='utf-8'))['cache_hits']==5
    path=folder/'05_script/v2/script.json';script=json.loads(path.read_text(encoding='utf-8'))
    script['beats'][0]['text']=script['beats'][0]['text'].replace('Cut','Stop')
    path.write_text(json.dumps(script),encoding='utf-8')
    run_job(job,config=cfg,root=root,from_stage='voice',up_to='voice')
    assert len(calls)==6


@pytest.mark.parametrize('fallback,expected_method',[(True,'whisper'),(False,'estimated')])
def test_alignment_fallback_chain(workspace: Any,monkeypatch: Any,fallback: bool,expected_method: str) -> None:
    root,cfg=workspace;spoken={};original=FakeTTS.synthesize
    def synth(self: Any,text: str,out_path: Path,**kwargs: Any) -> Any:
        spoken[out_path.name.split('.')[0]]=text.split()
        result=original(self,text,out_path,**kwargs);result.words=[];return result
    def transcribe(self: Any,media: Path,language: str | None = None) -> Transcript:
        tokens=spoken[media.stem] if fallback else ['unrelated']
        return Transcript([], [Word(word,i*350,(i+1)*350) for i,word in enumerate(tokens)])
    monkeypatch.setattr(FakeTTS,'synthesize',synth);monkeypatch.setattr(FakeTranscriber,'transcribe',transcribe)
    # Keep Part 3's fake transcription independent from the alignment-only fixture.
    job=create_job(config=cfg,root=root,script_file=owner_file(root))
    run_job(job,config=cfg,root=root,up_to='voice')
    voice=json.loads((root/'data/jobs'/job/'07_voice/v1/voice.json').read_text(encoding='utf-8'))
    assert set(voice['align_method'].values())=={expected_method}


def test_boundary_argument_compatibility(monkeypatch: Any) -> None:
    import asyncio,edge_tts
    from guideforge.providers.tts.edge_tts import stream_audio
    calls=[]
    class Stream:
        async def stream(self) -> Any:
            yield {'type':'audio','data':b'audio'}
            yield {'type':'WordBoundary','text':'hello','offset':0,'duration':1000000}
    def communicate(*args: Any,**kwargs: Any) -> Any:
        calls.append(kwargs)
        if 'boundary' in kwargs:raise TypeError("unexpected keyword argument 'boundary'")
        return Stream()
    monkeypatch.setattr(edge_tts,'Communicate',communicate)
    audio,words=asyncio.run(stream_audio('hello','test','+0%','+0Hz','+0%'))
    assert audio==b'audio' and words[0].end_ms==100
    assert calls[0]['boundary']=='WordBoundary' and 'boundary' not in calls[1]


def test_short_script_only_flow_and_missing_owner(workspace: Any) -> None:
    root,cfg=workspace
    source=root/'short.txt';source.write_text('Move now.',encoding='utf-8')
    job=create_job(config=cfg,root=root,script_file=source)
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    (root/'data/jobs'/job/'owner_script.txt').unlink()
    with pytest.raises(GuideForgeError,match='needs --script-file'):run_job(job,config=cfg,root=root)


def test_voice_transient_retry_reuses_completed_beat(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace;calls=[];original=FakeTTS.synthesize
    def synth(self: Any,text: str,*args: Any,**kwargs: Any) -> Any:
        calls.append(text)
        if len(calls)==2:raise TransientError('temporary speech network failure')
        return original(self,text,*args,**kwargs)
    monkeypatch.setattr(FakeTTS,'synthesize',synth)
    job=create_job('https://example.test/tts-retry',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,up_to='voice')=='queued'
    voice=json.loads((root/'data/jobs'/job/'07_voice/v1/voice.json').read_text(encoding='utf-8'))
    assert len(calls)==6 and voice['cache_hits']==1


def test_voice_listing_filters_and_offline(workspace: Any,monkeypatch: Any) -> None:
    from io import StringIO
    from rich.console import Console
    import guideforge.voice_cli as module
    _,cfg=workspace
    async def voices() -> list[dict[str,str]]:
        return [{'ShortName':'test-english','Locale':'en-GB','Gender':'Male'},{'ShortName':'test-other','Locale':'de-DE','Gender':'Female'}]
    monkeypatch.setattr(module,'list_edge_voices',voices)
    stream=StringIO();console=Console(file=stream)
    args=SimpleNamespace(action='list',lang='en',gender='Male')
    assert module.voices_command(args,cfg,console)==0
    assert 'test-english' in stream.getvalue() and 'test-other' not in stream.getvalue()
    async def offline() -> Any:raise ConnectionError('offline')
    monkeypatch.setattr(module,'list_edge_voices',offline)
    assert module.voices_command(args,cfg,console)==1
    assert 'offline' in stream.getvalue()


def test_owner_attachment_reopens_only_claim_count_cancel(workspace: Any) -> None:
    root,cfg=workspace;cfg.factcheck.min_usable_claims=99
    job=create_job('https://example.test/needs-owner',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root)=='cancelled'
    set_owner_script(job,owner_file(root),config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,from_stage='script',up_to='voice')=='queued'
    with closing(connect(root/'data/guideforge.db')) as db:
        from guideforge.db.repo import set_status
        set_status(db,job,'cancelled',error='Blocked by risk flag: mod_or_cheat_tool')
    set_owner_script(job,owner_file(root),config=cfg,root=root)
    with closing(connect(root/'data/guideforge.db')) as db:
        assert db.execute('SELECT status FROM jobs WHERE id=?',(job,)).fetchone()[0]=='cancelled'
