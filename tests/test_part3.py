from __future__ import annotations
import json
import math
import os
import shutil
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath, PurePosixPath
from types import SimpleNamespace
from typing import Any
import jsonschema
import pytest
from PIL import Image
from guideforge.config import load_config
from guideforge.contact_sheets import select_timestamps, sheet_layout, build_sheets
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.core.registry import get_stages
from guideforge.db.connection import connect, migrate
from guideforge.db.repo import source_used
from guideforge.errors import SourceError, TransientError, DuplicateSource
from guideforge.providers.base import Transcript, Segment
from guideforge.providers.download.ytdlp import map_download_error, YtdlpDownloader
from guideforge.providers.llm.fake import FakeLLM
from guideforge.schemas import load_schema
from guideforge.stages.s02_transcribe import format_transcript
from guideforge.stages.s03_understand import validate_understanding
from guideforge.urlnorm import normalize_source, file_fingerprint


def test_new_defaults(workspace: Any) -> None:
    root,_=workspace
    cfg=load_config(root)
    assert cfg.providers.download=='ytdlp' and cfg.providers.transcribe=='faster_whisper'
    assert cfg.download.max_duration_sec==600 and cfg.download.max_filesize_mb==500
    assert cfg.transcribe.model=='auto' and cfg.understand.max_frames==36
    assert cfg.cleanup.keep_source_days==7


@pytest.mark.parametrize('duration,scenes,interval,maximum',[(10,[],2,36),(60,[0,1,1.2,2,3,59.99],0.3,4),(0.05,[-1,99],2,36),(5,[-2,2.1,100],0.5,3)])
def test_timestamps(duration: float, scenes: list[float], interval: float, maximum: int) -> None:
    all_times=select_timestamps(duration,scenes,interval,10000)
    times=select_timestamps(duration,scenes,interval,maximum)
    assert times==sorted(set(times)) and len(times)<=maximum
    assert all(0<=t<=max(0,duration-0.1)+1e-6 for t in times)
    assert all(b-a>=0.5-1e-6 for a,b in zip(times,times[1:]))
    assert times[0]==all_times[0] and times[-1]==all_times[-1]


def test_transcript_format() -> None:
    assert format_transcript(Transcript([Segment(0,1000,'Hello'),Segment(65300,70000,'Next tip')],[]))=='[00:00] Hello\n[01:05] Next tip\n'


def test_contact_sheets(workspace: Any) -> None:
    root,_=workspace
    width,height,cell=sheet_layout(3,2,1024)
    assert (width,height,cell)==(1023,682,341)
    image=root/'frame.jpg'; Image.new('RGB',(100,200),'red').save(image)
    sheets=build_sheets([(float(i),image) for i in range(7)],root/'sheets',3,2,1024)
    assert len(sheets)==2
    with Image.open(sheets[0]) as sheet:
        assert sheet.size==(1023,682)
        assert sheet.getpixel((10,10))!=(255,0,0)


@pytest.mark.parametrize('message,kind',[('HTTP Error 503 Service Unavailable',TransientError),('connection timed out',TransientError),('Private video',SourceError),('login required',SourceError),('Video unavailable',SourceError),('429 Too Many Requests',SourceError),('empty media',SourceError)])
def test_download_errors(message: str, kind: type[Exception]) -> None:
    error=map_download_error(message,'https://www.instagram.com/reel/EXAMPLE')
    assert isinstance(error,kind)
    if 'login' in message.lower() or 'private' in message.lower():
        assert 'download.cookies_file' in str(error) and 'send me the video file instead' in str(error)


@pytest.mark.parametrize('path',[str(PureWindowsPath('Z:/clips/sample.mp4')),str(PurePosixPath('/','clips','sample.mp4'))])
def test_injected_source_paths(path: str) -> None:
    normalized=normalize_source(path,file_resolver=lambda value:Path(value),fingerprint=lambda _: 'a'*16)
    assert normalized==(str(Path(path)),'file:'+'a'*16,'file')


def test_real_source_fingerprint(workspace: Any) -> None:
    root,_=workspace
    path=root/'local.mp4'; path.write_bytes(b'abc')
    clean,key,kind=normalize_source(str(path))
    assert clean==str(path.resolve()) and kind=='file' and key=='file:'+file_fingerprint(path)
    assert len(key)==21
    assert normalize_source('https://youtu.be/abcdefghijk')[2]=='url'


def test_schema_and_clipping() -> None:
    data=FakeLLM().complete('understand','test',schema=load_schema('understand')).json
    assert data is not None
    jsonschema.validate(data,load_schema('understand'))
    data['claims'][0]['time_s']=100
    data['key_moments'][0]['time_s']=-1
    assert len(validate_understanding(data,4))==2
    assert data['claims'][0]['time_s']==4 and data['key_moments'][0]['time_s']==0
    data['claims'][0]['evidence']=''
    with pytest.raises(jsonschema.ValidationError): validate_understanding(data,4)


@pytest.mark.parametrize("metadata_duration",[None,4])
def test_ytdlp_options_and_cache(workspace: Any,monkeypatch: Any,metadata_duration: Any) -> None:
    root,cfg=workspace
    import yt_dlp
    import guideforge.providers.download.ytdlp as module
    captured=[]
    class Stub:
        def __init__(self,options: Any) -> None:
            captured.append(options)
        def __enter__(self) -> Any: return self
        def __exit__(self,*args: Any) -> None: pass
        def extract_info(self,url: str,download: bool) -> dict:
            (root/'cache/source.mp4').write_bytes(b'video')
            return {'duration':metadata_duration,'title':'title','uploader':'creator','description':'a'*3000,'extractor':'test'}
    monkeypatch.setattr(yt_dlp,'YoutubeDL',Stub)
    monkeypatch.setattr('guideforge.media.probe',lambda _: {'duration_s':4})
    monkeypatch.setattr(module.shutil,'which',lambda _:str(root/'bin/ffmpeg'))
    cfg.download.cookies_file='cookies.txt'; cfg.download.cookies_from_browser='chrome'
    provider=YtdlpDownloader(config=cfg,root=root)
    first=provider.fetch('https://example.com/video',root/'cache')
    assert provider.fetch('https://example.com/video',root/'cache')==first
    assert len(captured)==1 and len(first.meta['description'])==2000
    opts=captured[0]
    assert opts['noplaylist'] and opts['max_filesize']==500*1024*1024
    assert opts['cookiefile']==str(root/'cookies.txt') and 'cookiesfrombrowser' not in opts
    assert 'download.max_duration_sec' in opts['match_filter']({'duration':601})


def test_whisper_gpu_fallback_and_timings(workspace: Any,monkeypatch: Any,caplog: Any) -> None:
    root,cfg=workspace
    import guideforge.providers.transcribe.faster_whisper as module
    cfg.transcribe.device='cuda'
    calls=[]
    kwargs=[]
    class Model:
        def transcribe(self,path: str,**options: Any) -> Any:
            kwargs.append(options)
            segment=SimpleNamespace(start=0.125,end=1.275,text=' hello world ',words=[SimpleNamespace(word=' hello',start=0.125,end=0.5)])
            return iter([segment]),SimpleNamespace(language='en',language_probability=0.9)
    def create(name: str,device: str,compute: str,folder: Path) -> Any:
        calls.append((name,device,compute))
        if device=='cuda': raise RuntimeError('simulated CUDA init failure')
        return Model()
    monkeypatch.setattr(module,'create_model',create)
    provider=module.FasterWhisperTranscriber(config=cfg,root=root)
    result=provider.transcribe(root/'audio.wav')
    provider.transcribe(root/'audio.wav')
    assert calls==[('medium','cuda','float16'),('small','cpu','int8')]
    assert result.segments[0].start_ms==125 and result.segments[0].end_ms==1275
    assert result.words[0].word=='hello' and result.language=='en'
    assert kwargs[0]['word_timestamps'] and kwargs[0]['language'] is None
    assert 'simulated CUDA init failure' in caplog.text and 'docs/GPU.md' in caplog.text
    assert module.selection(cfg,0)==('medium','cuda','float16')
    cfg.transcribe.device='auto'
    assert module.selection(cfg,0)==('small','cpu','int8')


def test_fake_pipeline_seen_and_resumable(workspace: Any) -> None:
    root,cfg=workspace
    job=create_job('https://www.instagram.com/reel/PART3/',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    assert run_job(job,config=cfg,root=root,up_to='understand')=='queued'
    folder=root/'data/jobs'/job
    data=json.loads((folder/'03_understand/v1/understand.json').read_text(encoding='utf-8'))
    assert data['suitability']['is_gta_guide'] and len(data['sheets'])==2
    assert len(json.loads((folder/'02_transcribe/v1/transcript.json').read_text(encoding='utf-8'))['words'])==12
    assert not (folder/'01_ingest/v2').exists() and not (folder/'02_transcribe/v2').exists()
    with closing(connect(root/'data/guideforge.db')) as db:
        assert source_used(db,'instagram:PART3')
        assert db.execute('SELECT count(*) FROM seen_sources').fetchone()[0]==1
    with pytest.raises(DuplicateSource): create_job('https://www.instagram.com/reel/PART3/',config=cfg,root=root)


def test_non_gta_cancels_without_error(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    original=FakeLLM.complete
    def reject(self: Any,*args: Any,**kwargs: Any) -> Any:
        result=original(self,*args,**kwargs)
        result.json['suitability']={'is_gta_guide':False,'reason':'A cooking video.'}
        return result
    monkeypatch.setattr(FakeLLM,'complete',reject)
    job=create_job('https://example.com/not-gta',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root)=='cancelled'
    with closing(connect(root/'data/guideforge.db')) as db:
        assert db.execute('SELECT error FROM jobs WHERE id=?',(job,)).fetchone()[0]=='Not a GTA guide: A cooking video.'
    assert not (root/'data/jobs'/job/'04_research_factcheck').exists()


def test_cleanup_only_intended_files(workspace: Any) -> None:
    from guideforge.cleanup import cleanup
    root,cfg=workspace
    job=create_job('https://example.com/old',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='understand')
    data=root/'data'; folder=data/'jobs'/job
    old=(datetime.now(timezone.utc)-timedelta(days=10)).isoformat()
    for item in (data/'downloads').iterdir():
        os.utime(item,(0,0))
    with closing(connect(data/'guideforge.db')) as db:
        with db: db.execute('UPDATE jobs SET created_at=? WHERE id=?',(old,job))
        files,size=cleanup(data,db,7,dry_run=True)
        assert size>0 and (folder/'01_ingest/v1/source.mp4').exists()
        actual,freed=cleanup(data,db,7,dry_run=False)
        assert files==actual and size==freed
    assert not (folder/'01_ingest/v1/source.mp4').exists()
    assert not (folder/'01_ingest/v1/audio.wav').exists()
    assert (folder/'01_ingest/v1/meta.json').exists()
    assert (folder/'03_understand/v1/understand.json').exists()
    assert (folder/'02_transcribe/v1/transcript.json').exists()


def test_no_audio_transcript_is_empty(workspace: Any) -> None:
    root,cfg=workspace
    folder=root/'silent-stage'; folder.mkdir()
    ctx=SimpleNamespace(config=cfg,providers={'transcribe':None},previous=lambda _:SimpleNamespace(data={'has_audio':False}),stage_dir=lambda _:folder)
    result=get_stages()[1].run(ctx)
    assert result.data['has_speech'] is False and result.data['word_count']==0
    assert (folder/'transcript.txt').read_text(encoding='utf-8')==''
    assert json.loads((folder/'transcript.json').read_text(encoding='utf-8'))['words']==[]
