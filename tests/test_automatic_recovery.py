"""Basic recovery checks without a real Codex call, render or network request."""
from typing import Any
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.core.registry import get_stages
from guideforge.core.recovery import schedule_recovery
from guideforge.job_runtime import open_job
from guideforge.errors import ValidationFailure,QuotaExceeded
from guideforge.providers.base import LLMResult


def test_codex_routes_a_mismatch_to_an_earlier_stage_with_durable_limits(workspace: Any) -> None:
    root,cfg=workspace
    job=create_job('https://example.test/recovery',config=cfg,root=root)
    run_job(job,up_to='scene_plan',config=cfg,root=root)
    calls=[]
    with open_job(job,config=cfg,root=root) as ctx:
        ctx.config.llm.provider='codex_cli';ctx.config.recovery.max_attempts_per_stage=1
        def complete(task: str,prompt: str,**kwargs: Any) -> LLMResult:
            calls.append(prompt)
            assert kwargs['search'] is True and 'text_stack' in prompt
            return LLMResult('',{'action':'retry','retry_from':'script','instructions':'Keep the retained headline words in the corrected opening.','reason':'The retained headline does not match the revised narration.'},'fake',{})
        ctx.complete=complete
        stage=next(s for s in get_stages() if s.name=='scene_plan')
        assert schedule_recovery(ctx,stage,ValidationFailure(['Headline mismatch']))
        assert ctx.db.execute('SELECT value FROM kv WHERE key=?',('resume:'+job,)).fetchone()[0]=='script'
        assert ctx.db.execute('SELECT status FROM jobs WHERE id=?',(job,)).fetchone()[0]=='queued'
        assert (ctx.job_dir/'repairs/script.json').is_file()
        assert not schedule_recovery(ctx,stage,ValidationFailure(['Still mismatched']))
        assert not schedule_recovery(ctx,stage,QuotaExceeded('Budget exhausted'))
        assert len(calls)==1


def test_worker_keeps_the_automatic_repair_resume_target(workspace: Any,monkeypatch: Any) -> None:
    from guideforge.bot.runner import JobRunner
    from guideforge.bot.messenger import FakeMessenger
    from contextlib import nullcontext
    from guideforge.db.connection import connect
    root,cfg=workspace;job=create_job('https://example.test/worker-recovery',config=cfg,root=root)
    monkeypatch.setattr('guideforge.bot.runner.keep_awake',nullcontext)
    def execute(identity: str,**kwargs: Any) -> str:
        db=connect(root/'data/guideforge.db')
        with db:db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',('resume:'+identity,'script'))
        db.close();return 'queued'
    runner=JobRunner(cfg,root,FakeMessenger(),lambda identity:None,execute=execute)
    assert runner.run_once()
    db=connect(root/'data/guideforge.db')
    assert db.execute('SELECT value FROM kv WHERE key=?',('resume:'+job,)).fetchone()[0]=='script'
    db.close()


def test_recovery_receives_the_actual_tool_stderr() -> None:
    import subprocess
    from guideforge.errors import ToolError
    from guideforge.core.recovery import failure_details
    cause=subprocess.CalledProcessError(234,['ffmpeg'],stderr='ff_frame_thread_encoder_init failed')
    error=ToolError('External tool ffmpeg exited with status 234');error.__cause__=cause
    assert failure_details(error)[1]['stderr']=='ff_frame_thread_encoder_init failed'


def test_optional_map_sampling_failure_keeps_original_map_frames(tmp_path: Any,monkeypatch: Any) -> None:
    from types import SimpleNamespace
    from guideforge.car_guide import refine_maps
    from guideforge.errors import ToolError
    def fail(*args: Any) -> None:raise ToolError('Screenshot unavailable')
    monkeypatch.setattr('guideforge.media.extract_frame',fail)
    data={'key_moments':[{'id':'original-map','kind':'map','time_s':2}]}
    ctx=SimpleNamespace(config=SimpleNamespace(understand=SimpleNamespace(sheet_cols=2,sheet_rows=2),llm=SimpleNamespace(max_images=1)))
    warnings=refine_maps(ctx,data,tmp_path/'source.mp4',tmp_path,10,{'map_scan_step_seconds':1,'map_scan_radius_seconds':1,'map_scan_max_frames':3})
    assert data['key_moments'][0]['id']=='original-map'
    assert 'retaining' in warnings[0]
