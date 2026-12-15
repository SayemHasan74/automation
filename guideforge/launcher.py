"""Double-click entry: start one background server and open its home screen."""
import json
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from filelock import FileLock
from guideforge.config import load_config
from guideforge.paths import repo_root,ensure_data,venv_python
from guideforge.platform_utils import detached_options,configure_tool_path
from guideforge.subprocess_utils import launch_detached


def server_ready(address: str) -> bool:
    try:
        with urllib.request.urlopen(address+'api/state',timeout=1) as response:
            value=json.load(response)
        return isinstance(value,dict) and value.get('online') is True and 'runner_status' in value
    except (OSError,ValueError,urllib.error.URLError):return False


def ensure_server(root: Path | None = None) -> str:
    root=root or repo_root();config=load_config(root);data=ensure_data(config,root)
    configure_tool_path(config.app.tool_search_paths,root)
    host=config.dashboard.host
    if host in {'0.0.0.0','::'}:host='127.0.0.1'
    if ':' in host:host='['+host+']'
    address=f'http://{host}:{config.dashboard.port}/'
    with FileLock(data/'launcher.lock',timeout=15):
        if server_ready(address):return address
        python=venv_python(root)
        if not python.is_file():raise RuntimeError('Run the platform setup script first to create .venv.')
        log=data/'logs/dashboard-server.log'
        launch_detached([str(python),str(root/'run.py'),'serve'],cwd=root,output=log,options=detached_options())
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            if server_ready(address):return address
            time.sleep(.25)
        raise RuntimeError(f'The app did not start. Check {log}')


def main() -> int:
    try:
        address=ensure_server()
        webbrowser.open(address+f'?fresh={time.time_ns()}#/')
        print('GuideForge is running. You can close this launcher window.')
        return 0
    except Exception as exc:
        print('Could not open GuideForge: '+str(exc))
        return 1


if __name__=='__main__':raise SystemExit(main())
