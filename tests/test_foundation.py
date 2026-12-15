from typing import Any
import json
import logging
from collections import Counter
from contextlib import closing
from pathlib import Path
import pytest
from guideforge.core.context import JobContext
from guideforge.core.jobs import create_job, approve_job
from guideforge.core.pipeline import run_job
from guideforge.core.quota import Quota
from guideforge.core.registry import get_stages
from guideforge.db.connection import connect, migrate
from guideforge.db.repo import source_used
from guideforge.errors import ApprovalRequired, DuplicateSource, QuotaExceeded, TransientError
from guideforge.paths import sanitize_name
from guideforge.providers.registry import get_provider, register
from guideforge.stages._fake import fake_stage

URL='https://www.instagram.com/reel/TEST123/'

def database(root: Any) -> Any:
    return connect(root/'data/guideforge.db')

def test_migrations(workspace: Any) -> Any:
    root,_=workspace
    db=database(root)
    try:
        migrate(db); migrate(db)
        assert db.execute('SELECT count(*) FROM schema_migrations').fetchone()[0]==4
        assert db.execute('PRAGMA foreign_keys').fetchone()[0]==1
        assert db.execute('PRAGMA journal_mode').fetchone()[0]=='wal'
    finally: db.close()


def test_pipeline_review_export_duplicate(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    with closing(database(root)) as db:
        assert db.execute('SELECT count(*) FROM job_stages').fetchone()[0]==12
        assert source_used(db,'instagram:TEST123')
        assert not db.execute("SELECT 1 FROM job_stages WHERE stage='publish'").fetchone()
    with pytest.raises(DuplicateSource): create_job(URL,config=cfg,root=root)
    approve_job(job,config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,dry_run=True)=='published'
    assert run_job(job,config=cfg,root=root)=='published'
    for platform in cfg.platforms.enabled:
        folder=root/'data/exports'/job/platform
        assert (folder/'video.mp4').exists()
        assert json.loads((folder/'post.json').read_text(encoding='utf-8'))['platform']==platform
        assert (folder/'post.txt').exists()
    with closing(database(root)) as db:
        assert db.execute('SELECT count(*) FROM posts').fetchone()[0]==4
    forced=create_job(URL,config=cfg,root=root,force=True)
    assert forced!=job


def instrument(stages: Any,counters: Any) -> Any:
    for stage in stages:
        original=stage.run
        def counted(ctx: Any, stage: Any=stage, original: Any=original) -> Any:
            counters[stage.name]+=1
            return original(ctx)
        stage.run=counted


def test_resume_counters_and_style(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    stages=get_stages(); counts=Counter(); instrument(stages,counts)
    run_job(job,config=cfg,root=root,stages=stages)
    before=counts.copy()
    run_job(job,config=cfg,root=root,stages=stages)
    assert counts==before
    style=root/'style/style_guide.md'
    style.write_text(style.read_text(encoding='utf-8')+'\n- Keep each tip concrete.\n',encoding='utf-8')
    run_job(job,config=cfg,root=root,stages=stages)
    assert all(counts[n]==1 for n in ['ingest','transcribe','understand','research_factcheck'])
    assert all(counts[s.name]==2 for s in stages[4:12] if s.uses_style)
    assert counts['qc']==counts['review_gate']==1
    assert not (root/'data/jobs'/job/'01_ingest/v2').exists()
    assert (root/'data/jobs'/job/'05_script/v2/.done').exists()


def test_version_invalidates_downstream(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    stages=get_stages(); counts=Counter(); instrument(stages,counts)
    run_job(job,config=cfg,root=root,stages=stages)
    stages[2].version='2'
    run_job(job,config=cfg,root=root,stages=stages)
    assert counts['ingest']==counts['transcribe']==1
    assert counts['understand']==2
    assert all(counts[s.name]==1 for s in stages[3:12])  # identical primary content stays reusable


def test_failure_resume_and_transient_retry(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    stages=get_stages(); counts=Counter(); instrument(stages,counts)
    original=stages[3].run
    def fail(ctx: Any) -> Any: raise ValueError('deliberate failure')
    stages[3].run=fail
    with pytest.raises(ValueError,match='deliberate'): run_job(job,config=cfg,root=root,stages=stages)
    with closing(database(root)) as db:
        row=db.execute("SELECT * FROM job_stages WHERE stage='research_factcheck'").fetchone()
        assert row['status']=='failed' and 'Traceback' in row['error']
    assert not (root/'data/jobs'/job/'04_research_factcheck/v1/.done').exists()
    attempts=[]
    def transient(ctx: Any) -> Any:
        attempts.append(1)
        if len(attempts)==1: raise TransientError('retry me')
        return original(ctx)
    stages[3].run=transient
    assert run_job(job,config=cfg,root=root,stages=stages)=='awaiting_review'
    assert len(attempts)==2
    assert counts['understand']==1
    assert (root/'data/jobs'/job/'04_research_factcheck/v2/.done').exists()


def test_quota(workspace: Any) -> Any:
    root,cfg=workspace
    cfg.limits.max_videos_per_day=1; cfg.limits.max_llm_calls_per_day=1
    with closing(database(root)) as db:
        migrate(db); q=Quota(db,cfg)
        for kind in ['video','llm_call']:
            q.check_and_increment(kind)
            with pytest.raises(QuotaExceeded,match='Daily'): q.check_and_increment(kind)
        db.execute("INSERT INTO usage VALUES ('2000-01-01','video',999)")
        db.commit()
        assert db.execute("SELECT count(*) FROM usage").fetchone()[0]==3


def test_model_precedence(workspace: Any) -> Any:
    root,cfg=workspace
    cfg.llm.models.default='config-default';cfg.llm.models.script='config-script'
    with closing(database(root)) as db:
        ctx=JobContext('test',root,cfg,{}, {},db,logging.getLogger('test'))
        assert ctx.model_for('script')=='config-script'
        assert ctx.model_for('unknown')=='config-default'
        ctx.model_overrides={'default':'job-default','script':'job-script'}
        assert ctx.model_for('script')=='job-script'
        ctx.cli_model='cli-all'; assert ctx.model_for('script')=='cli-all'
        ctx.cli_models={'script':'cli-task'}; assert ctx.model_for('script')=='cli-task'
        ctx.cli_models={'script':''}; assert ctx.model_for('script')==''
        ctx.cli_models={};ctx.cli_model=None;ctx.model_overrides={}
        cfg.llm.models.script='';cfg.llm.models.default=''
        assert ctx.model_for('script')==''


def test_publish_guard_and_revoked_approval(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    run_job(job,config=cfg,root=root)
    with pytest.raises(ApprovalRequired): run_job(job,from_stage='publish',config=cfg,root=root)
    # Restore waiting status by normal resume, then approve.
    run_job(job,config=cfg,root=root)
    approve_job(job,config=cfg,root=root)
    (root/'style/feedback_rules.md').write_text('# Feedback rules\n- Use shorter hooks.\n',encoding='utf-8')
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    assert not (root/'data/exports'/job).exists()


def test_missing_commit_marker_reruns(workspace: Any) -> Any:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='transcribe')
    (root/'data/jobs'/job/'02_transcribe/v1/.done').unlink()
    run_job(job,config=cfg,root=root,up_to='transcribe')
    assert (root/'data/jobs'/job/'02_transcribe/v2/.done').exists()


@pytest.mark.parametrize('value,expected',[('../../evil','_.._evil'),('hello world','hello world'),('CON','_CON'),('a:b?c','a_b_c')])
def test_sanitizer(value: Any,expected: Any) -> Any:
    assert sanitize_name(value)==expected
    assert '/' not in sanitize_name(value)


def test_sanitizer_empty() -> Any:
    with pytest.raises(ValueError): sanitize_name('..')


def test_provider_extension() -> Any:
    @register('tts','test-extension')
    class Extension: pass
    assert isinstance(get_provider('tts','test-extension'),Extension)
    with pytest.raises(Exception,match='Available:'):
        get_provider('tts','missing-provider')


def test_platform_specs_invalidate_packaging(workspace: Any) -> None:
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    stages=get_stages(); counts=Counter(); instrument(stages,counts)
    run_job(job,config=cfg,root=root,stages=stages)
    path=root/'config/platforms.json'
    specs=json.loads(path.read_text(encoding='utf-8'))
    specs['tiktok']['enabled']=False
    path.write_text(json.dumps(specs),encoding='utf-8')
    run_job(job,config=cfg,root=root,stages=stages)
    assert counts['qc']==1 and counts['packaging']==2
    result=json.loads((root/'data/jobs'/job/'11_packaging/v2/result.json').read_text(encoding='utf-8'))
    assert len(result['data']['packages'])==3


def test_cancellation_between_stages(workspace: Any) -> None:
    from guideforge.db.repo import set_status
    root,cfg=workspace
    job=create_job(URL,config=cfg,root=root)
    stages=get_stages()
    original=stages[0].run
    def cancel(ctx: Any) -> Any:
        result=original(ctx)
        set_status(ctx.db,ctx.job_id,'cancelled')
        return result
    stages[0].run=cancel
    assert run_job(job,config=cfg,root=root,stages=stages)=='cancelled'
    assert not (root/'data/jobs'/job/'02_transcribe').exists()
    assert run_job(job,config=cfg,root=root)=='cancelled'


def test_subprocess_contract(monkeypatch: Any) -> None:
    import subprocess
    from guideforge.errors import ToolError
    from guideforge.subprocess_utils import run_command
    captured={}
    def success(args: Any, **kwargs: Any) -> Any:
        captured.update(kwargs)
        return subprocess.CompletedProcess(args,0,'ok','')
    monkeypatch.setattr(subprocess,'run',success)
    assert run_command(['fake-tool','argument'],timeout=3).stdout=='ok'
    assert captured['timeout']==3 and captured['capture_output'] is True
    assert captured['encoding']=='utf-8'
    def timeout(args: Any, **kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(args,kwargs['timeout'])
    monkeypatch.setattr(subprocess,'run',timeout)
    with pytest.raises(ToolError,match='timed out after 3'):
        run_command(['fake-tool'],timeout=3)
