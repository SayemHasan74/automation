from typing import Any
from functools import partial
import json
from pathlib import Path
from types import SimpleNamespace
from rich.console import Console
from io import StringIO
from guideforge import cli
from guideforge.core.jobs import create_job, approve_job
from guideforge.core.pipeline import run_job


def test_cli_flow(workspace: Any,monkeypatch: Any,capsys: Any) -> Any:
    root,cfg=workspace
    cfg.llm.provider='codex_cli'
    monkeypatch.setattr(cli,'get_config',lambda:cfg)
    monkeypatch.setattr(cli,'create_job',partial(create_job,root=root))
    monkeypatch.setattr(cli,'run_job',partial(run_job,root=root))
    monkeypatch.setattr(cli,'approve_job',partial(approve_job,root=root))
    assert cli.main(['make','https://www.instagram.com/reel/CLI123/','--dry-run'])==0
    output=capsys.readouterr().out
    assert 'awaiting_review' in output
    job=next((root/'data/jobs').iterdir()).name
    snapshot=json.loads((root/'data/jobs'/job/'job.json').read_text(encoding='utf-8'))
    assert snapshot['config']['llm']['provider']=='fake'  # dry-run style picking and later resumes remain offline
    assert cli.main(['jobs','approve',job])==0
    assert cli.main(['jobs','resume',job,'--dry-run'])==0
    assert len(list((root/'data/exports'/job).iterdir()))==4
    assert cli.main(['make','https://www.instagram.com/reel/CLI123/','--dry-run'])==1
    assert cli.main(['make','https://www.instagram.com/reel/CLI123/','--dry-run','--force'])==0
    for command in ['preview','redo','bot','schedule','voices','stylefrom','post']:
        assert cli.main([command])==2


def test_doctor_without_tools(workspace: Any,monkeypatch: Any) -> Any:
    root,cfg=workspace
    monkeypatch.setattr(cli,'repo_root',lambda:root)
    monkeypatch.setattr(cli,'ensure_data',lambda cfg: (root/'data').mkdir(exist_ok=True))
    monkeypatch.setattr(cli.shutil,'which',lambda tool:None)
    output=StringIO()
    assert cli.doctor(cfg,Console(file=output,width=120))==0
    assert 'GuideForge doctor' in output.getvalue()
    assert 'WARN' in output.getvalue()


def test_prompt_skips_non_tty(workspace: Any,monkeypatch: Any) -> Any:
    _,cfg=workspace
    monkeypatch.setattr(cli.sys,'stdin',SimpleNamespace(isatty=lambda:False))
    monkeypatch.setattr('builtins.input',lambda: (_ for _ in ()).throw(AssertionError('must not prompt')))
    assert cli.choose_model(cfg,True,Console(file=StringIO())) is None


def test_prompt_free_text(workspace: Any,monkeypatch: Any) -> Any:
    _,cfg=workspace
    monkeypatch.setattr(cli.sys,'stdin',SimpleNamespace(isatty=lambda:True))
    monkeypatch.setattr('builtins.input',lambda:'my future model')
    assert cli.choose_model(cfg,True,Console(file=StringIO()))=='my future model'
    monkeypatch.setattr('builtins.input',lambda:'0')
    assert cli.choose_model(cfg,True,Console(file=StringIO()))==''
