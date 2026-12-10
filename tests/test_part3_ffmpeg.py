from __future__ import annotations
import json
import shutil
from pathlib import Path
from typing import Any
import pytest
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.media import tool
from guideforge.subprocess_utils import run_command

pytestmark=[pytest.mark.needs_ffmpeg,pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='ffmpeg/ffprobe not installed')]


def test_real_media_ingest_and_understand(workspace: Any) -> None:
    root,cfg=workspace
    source=root/'test.mp4'
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','testsrc2=size=320x240:rate=10','-f','lavfi','-i','sine=frequency=440:sample_rate=16000','-t','4','-c:v','libx264','-c:a','aac',str(source)],timeout=30)
    cfg.providers.download='ytdlp'
    job=create_job(str(source),config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,up_to='understand')=='queued'
    folder=root/'data/jobs'/job
    meta=json.loads((folder/'01_ingest/v1/meta.json').read_text(encoding='utf-8'))
    assert meta['width']==320 and meta['height']==240 and meta['has_audio']
    assert 3.9<meta['duration_s']<4.2 and meta['fps']==10
    assert (folder/'01_ingest/v1/audio.wav').exists()
    assert (folder/'03_understand/v1/sheets/sheet_01.jpg').exists()
    assert (folder/'03_understand/v1/frames/key_map.jpg').exists()
