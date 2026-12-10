"""All operating-system-specific behavior is contained here."""
import os
import sys
from pathlib import Path
from uuid import uuid4

def is_windows() -> bool:
    return sys.platform == "win32"

def is_macos() -> bool:
    return sys.platform == "darwin"

def venv_executable(root: Path) -> Path:
    return root / ".venv" / ("Scripts" if is_windows() else "bin") / ("python.exe" if is_windows() else "python")

def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def install_command(tool: str) -> str:
    windows = {"python": "winget install Python.Python.3.11", "node": "winget install OpenJS.NodeJS.LTS", "ffmpeg": "winget install Gyan.FFmpeg", "git": "winget install Git.Git", "codex": "npm install -g @openai/codex", "gpu": "winget install Nvidia.GeForceExperience"}
    mac = {"python": "brew install python@3.11", "node": "brew install node@20", "ffmpeg": "brew install ffmpeg", "git": "brew install git", "codex": "npm install -g @openai/codex", "gpu": "Use Metal/CPU"}
    return (windows if is_windows() else mac).get(tool, tool)


def gpu_label() -> str | None:
    return "Metal/CPU" if is_macos() else None

def env_fix() -> str:
    return "notepad .env" if is_windows() else "open -e .env"

def disk_fix() -> str:
    return "Free at least 20 GB: cleanmgr" if is_windows() else 'Free at least 20 GB: open -a "System Settings"'


def process_group_options() -> dict[str, object]:
    return {} if is_windows() else {"start_new_session": True}

def process_tree_command(pid: int) -> list[str] | None:
    if not is_windows():
        return None
    import shutil
    from guideforge.errors import ToolError
    executable = shutil.which("taskkill")
    if executable is None:
        raise ToolError("taskkill is required to terminate a timed-out process tree")
    return [executable, "/PID", str(pid), "/T", "/F"]

def kill_process_group(pid: int) -> None:
    import signal
    if not is_windows():
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def existing_source_file(arg: str) -> Path | None:
    path = Path(arg).expanduser()
    return path.resolve() if path.is_file() else None

def looks_like_file_path(arg: str) -> bool:
    from pathlib import PureWindowsPath
    return bool(PureWindowsPath(arg).drive) or arg.startswith(("/", "~", "./", "../", ".\\"))

def prepare_cuda_dlls() -> list[object]:
    """Retain returned directory handles for the lifetime of the loaded model."""
    if not is_windows():
        return []
    import site
    handles: list[object] = []
    for base in [*site.getsitepackages(), site.getusersitepackages()]:
        for name in ("cublas", "cudnn"):
            folder = Path(base) / "nvidia" / name / "bin"
            if folder.is_dir():
                handles.append(os.add_dll_directory(str(folder)))
    return handles


def atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    try:
        temporary.write_bytes(data)
        os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)


def executable_arguments(args: list[str]) -> list[str]:
    """Use npm's JS entry directly on Windows, retaining legacy batch fixtures."""
    if not is_windows() or Path(args[0]).suffix.lower() not in {".cmd",".bat"}:
        return args
    import shutil
    executable=Path(args[0])
    entry=executable.parent/"node_modules"/"@openai"/"codex"/"bin"/"codex.js"
    node=shutil.which("node")
    if executable.stem.lower()=="codex" and entry.is_file() and node:
        return [node,str(entry),*args[1:]]
    return args


def private_file(path: Path) -> None:
    if is_macos():path.chmod(0o600)


def open_browser(url: str) -> None:
    import webbrowser
    webbrowser.open(url)


def hostname() -> str:
    import socket
    return socket.gethostname()


def detached_options() -> dict[str,object]:
    import subprocess
    return {'creationflags':getattr(subprocess,'DETACHED_PROCESS',8)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',512)} if is_windows() else {'start_new_session':True}


def awake_command(pid: int) -> list[str] | None:
    import shutil
    executable=shutil.which('caffeinate') if is_macos() else None
    return [executable,'-i','-w',str(pid)] if executable else None


def execution_state(enabled: bool) -> None:
    if is_windows():
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if enabled else 0))


from contextlib import contextmanager
from typing import Iterator

@contextmanager
def keep_awake() -> Iterator[None]:
    from guideforge.subprocess_utils import background_child
    command=awake_command(os.getpid());execution_state(True)
    try:
        if command:
            with background_child(command,timeout=86400):yield
        else:yield
    finally:execution_state(False)


def restart_command(root: Path) -> list[str]:
    return [str(venv_executable(root)),str(root/'run.py'),'bot']


def restart_self(root: Path | None = None) -> None:
    from guideforge.paths import repo_root
    from guideforge.subprocess_utils import launch_detached
    root=root or repo_root();launch_detached(restart_command(root),cwd=root,output=root/'data/logs/bot-restart.log',options=detached_options())
    exit_process()


def exit_process() -> None:
    os._exit(0)


def update_command(root: Path) -> list[str]:
    import shutil
    from guideforge.errors import GuideForgeError
    name='powershell' if is_windows() else 'bash';executable=shutil.which(name)
    if executable is None:raise GuideForgeError(f'{name} is required for updates')
    return [executable,'-NoProfile','-ExecutionPolicy','Bypass','-File',str(root/'scripts/update_windows.ps1')] if is_windows() else [executable,str(root/'scripts/update_mac.sh')]
