"""One basic launcher check: start once, reuse on the next double-click."""
from typing import Any
from guideforge.launcher import ensure_server


def test_launcher_starts_once_and_reuses_the_running_server(workspace: Any,monkeypatch: Any) -> None:
    root,_=workspace;calls=[];ready=iter((False,True,True))
    monkeypatch.setattr('guideforge.launcher.server_ready',lambda address:next(ready))
    monkeypatch.setattr('guideforge.launcher.venv_python',lambda base:base/'run.py')
    (root/'run.py').write_text('',encoding='utf-8')
    monkeypatch.setattr('guideforge.launcher.launch_detached',lambda args,**options:calls.append((args,options)))
    first=ensure_server(root);assert ensure_server(root)==first
    assert len(calls)==1 and calls[0][0][-1]=='serve'
    assert calls[0][1]['cwd']==root


def test_gui_launch_restores_configured_tools_with_a_minimal_path(tmp_path: Any,monkeypatch: Any) -> None:
    import os
    import shutil
    from guideforge.platform_utils import configure_tool_path
    tools=tmp_path/'installed tools';tools.mkdir()
    candidate=tools/'guideforge_probe.exe';candidate.write_text('probe',encoding='utf-8');candidate.chmod(0o755)
    monkeypatch.setenv('PATH',str(tmp_path/'empty'))
    assert shutil.which(candidate.name) is None
    configure_tool_path([str(tools)],tmp_path)
    assert shutil.which(candidate.name)==str(candidate)
    configure_tool_path([str(tools)],tmp_path)
    assert os.environ['PATH'].split(os.pathsep).count(str(tools))==1
