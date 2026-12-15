from typing import Any
import shutil
from pathlib import Path
import pytest
import yt_dlp  # Import its Popen subclass before test guards replace subprocess.Popen.
from guideforge.config import load_config
from guideforge.core.jobs import dry_config
from guideforge.paths import repo_root

@pytest.fixture(autouse=True)
def no_network_or_tools(monkeypatch: Any, request: Any) -> Any:
    if request.node.get_closest_marker('browser'):return  # Explicit loopback-only fake-server integration.
    def forbidden(*args, **kwargs) -> Any:
        raise AssertionError("Tests cannot launch real tools or use the network")
    import subprocess
    import socket
    if request.node.get_closest_marker("codex_stub") or request.node.get_closest_marker("render_stub") or request.node.get_closest_marker("needs_ffmpeg") or request.node.get_closest_marker("needs_node"):
        original_popen = subprocess.Popen
        fakes = (Path(__file__).parent / "fakes").resolve()
        def guarded_popen(args: Any, *positional: Any, **kwargs: Any) -> Any:
            executable = Path(args[0]).resolve()
            from guideforge.platform_utils import is_windows
            stub = executable.parent == fakes and executable.name.lower() in {"codex", "codex.cmd", "node", "node.cmd"}
            tree_kill = is_windows() and executable.name.lower() in {"taskkill", "taskkill.exe"}
            media = request.node.get_closest_marker("needs_ffmpeg") and executable.name.lower() in {"ffmpeg", "ffmpeg.exe", "ffprobe", "ffprobe.exe"}
            node = request.node.get_closest_marker("needs_node") and executable.name.lower() in {"node", "node.exe", "ffmpeg", "ffmpeg.exe", "ffprobe", "ffprobe.exe"}
            if not (stub or tree_kill or media or node):
                raise AssertionError(f"Only the local Codex stub is permitted: {executable.name}")
            if kwargs.get("shell"):
                raise AssertionError("Shell execution is forbidden")
            return original_popen(args, *positional, **kwargs)
        monkeypatch.setattr(subprocess,"Popen",guarded_popen)
    else:
        monkeypatch.setattr(subprocess,"run",forbidden)
        monkeypatch.setattr(subprocess,"Popen",forbidden)
    monkeypatch.setattr(socket,"create_connection",forbidden)
    monkeypatch.setattr(socket.socket,"connect",forbidden)

@pytest.fixture
def workspace(tmp_path: Any, monkeypatch: Any) -> Any:
    import os
    for key in list(os.environ):
        if key.startswith('GUIDEFORGE__'):
            monkeypatch.delenv(key)
    for folder in ['config','style','prompts']:
        shutil.copytree(repo_root()/folder,tmp_path/folder,ignore=shutil.ignore_patterns('local.json','profiles'))
    (tmp_path/'assets/fonts').mkdir(parents=True,exist_ok=True)
    for font in (repo_root()/'assets/fonts').glob('default_*.woff'):
        shutil.copyfile(font,tmp_path/'assets/fonts'/font.name)
    import json
    visual=tmp_path/'style/visual.json';content=json.loads(visual.read_text(encoding='utf-8'));content['background'].update(active='',file='',mode='fallback');visual.write_text(json.dumps(content),encoding='utf-8')
    config = dry_config(load_config(tmp_path))
    config.limits.max_videos_per_day = 100
    config.limits.max_llm_calls_per_day = 1000
    return tmp_path,config
