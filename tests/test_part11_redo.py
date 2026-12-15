"""Reproduce feedback that reports new versions without making the requested change."""
from typing import Any
import pytest
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.redo import apply_feedback

@pytest.mark.parametrize('feedback,expected',[
    ('make the hook punchier','script'),
    ('make the voice slower','voice'),
    ('different music','render'),
    ('make the visuals darker','visuals'),
    ('change the on-screen text','scene_plan'),
    ('better title for YouTube','packaging'),
    ('make it better','script'),
])
def test_feedback_changes_requested_output_or_explains_no_change(workspace: Any,feedback: str,expected: str) -> None:
    root,cfg=workspace
    job=create_job('https://www.instagram.com/reel/PART11REDO/',root=root,config=cfg)
    assert run_job(job,root=root,config=cfg)=='awaiting_review'
    result=apply_feedback(job,feedback,root=root,config=cfg)
    stages=[value.split(' v')[0] for value in result['versions_created']]
    assert expected in stages, result
    assert 'changes' in result and isinstance(result['changes'],dict)
    changed=result['changes'].get(expected,{})
    assert changed.get('changed') or ('Nothing changed because' in result['summary'] and result.get('no_change'))

@pytest.mark.parametrize('entry',['cli','telegram'])
@pytest.mark.parametrize('feedback,target',[
    ('change the hook','script'),('make the voice slower','voice'),('different music','render'),
    ('make the visuals darker','visuals'),('change the on-screen text','scene_plan'),
    ('better title for YouTube','packaging'),('make it better','script'),
])
def test_cli_and_telegram_use_the_same_redo_engine(workspace: Any,monkeypatch: Any,entry: str,feedback: str,target: str) -> None:
    root,cfg=workspace;job=create_job('https://example.test/redo-boundaries',root=root,config=cfg);run_job(job,root=root,config=cfg)
    import guideforge.redo as redo
    observed=[];original=redo.redo_job
    if entry=='cli':
        from guideforge import cli
        monkeypatch.setattr(cli,'get_config',lambda:cfg)
        def wrapped(*args: Any,**kwargs: Any) -> dict:
            result=original(*args,**{**kwargs,'root':root});observed.append(result);return result
        monkeypatch.setattr(redo,'redo_job',wrapped)
        monkeypatch.setattr(redo,'explain_feedback',lambda *args,**kwargs:{'targets':[target]})
        assert cli.main(['redo',job,'--feedback',feedback,'--explain'])==0
    else:
        from guideforge.bot import handlers
        from guideforge.bot.messenger import FakeMessenger
        original_apply=redo.apply_feedback
        def applied(*args: Any,**kwargs: Any) -> dict:
            assert args[2]=='telegram';result=original_apply(*args,**kwargs);observed.append(result);return result
        monkeypatch.setattr(redo,'apply_feedback',applied);monkeypatch.setattr(handlers,'review_job',lambda *args:None)
        messenger=FakeMessenger();ctx=handlers.BotContext(cfg,root,messenger,1,dry_run=True)
        handlers.handle_text(ctx,1,f'/redo {job} {feedback}')
        assert any('Changes:' in event.get('text','') or 'Nothing changed' in event.get('text','') for event in messenger.events)
    result=observed[0];assert any(v.startswith(target+' v') for v in result['versions_created'])
    assert result['changes'].get(target,{}).get('changed') or result['no_change']


def test_redo_clears_pins_and_identical_content_stays_cached(workspace: Any) -> None:
    root,cfg=workspace;job=create_job('https://example.test/pins',root=root,config=cfg);run_job(job,root=root,config=cfg)
    from guideforge.versions import use_version
    from guideforge.db.connection import connect
    use_version(job,'script',1,root=root,config=cfg)
    result=apply_feedback(job,'change the hook',root=root,config=cfg,through='packaging')
    assert 'script v2' in result['versions_created']
    with connect(root/'data/guideforge.db') as db:
        assert not db.execute('SELECT 1 FROM kv WHERE key=?',(f'pin:{job}:script',)).fetchone()
        before=db.execute('SELECT count(*) FROM job_stages').fetchone()[0]
    run_job(job,root=root,config=cfg,up_to='packaging')
    with connect(root/'data/guideforge.db') as db:assert db.execute('SELECT count(*) FROM job_stages').fetchone()[0]==before
    repeated=apply_feedback(job,'change the hook',root=root,config=cfg,through='packaging')
    assert repeated['no_change'] and 'Nothing changed because' in repeated['summary']
