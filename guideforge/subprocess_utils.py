from __future__ import annotations
"""The only gateway to external processes."""
import subprocess
from typing import Callable, TextIO
from pathlib import Path
from guideforge.errors import ToolError

def run_command(args: list[str], *, timeout: int, cwd: Path | None = None,on_line: Callable[[str],None] | None = None) -> subprocess.CompletedProcess[str]:
    if not isinstance(args, list) or not args or timeout <= 0:
        raise ValueError("Provide a nonempty argument list and a positive timeout")
    from guideforge.activity import current
    if current() or on_line:
        result=run_streaming(args,timeout,on_line or (lambda line:None),cwd=cwd)
        if result.returncode:
            exc=subprocess.CalledProcessError(result.returncode,args,output=result.stdout,stderr=result.stderr)
            raise ToolError(f"External tool {Path(args[0]).name} exited with status {result.returncode}") from exc
        return result
    from guideforge.platform_utils import executable_arguments
    args=executable_arguments(args)
    try:
        return subprocess.run(args, timeout=timeout, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", check=True)
    except subprocess.TimeoutExpired as exc:
        raise ToolError(f"External tool {Path(args[0]).name} timed out after {timeout} seconds") from exc
    except subprocess.CalledProcessError as exc:
        raise ToolError(f"External tool {Path(args[0]).name} exited with status {exc.returncode}") from exc
    except OSError as exc:
        # Arguments and output can contain credentials; include only a safe error code.
        raise ToolError(f"External tool {Path(args[0]).name} could not start (errno {exc.errno})") from exc


def run_with_timeout_killtree(args: list[str], input_text: str, timeout: int | float, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Capture UTF-8 output and kill descendants as well as the parent on timeout."""
    from guideforge.errors import TransientError
    from guideforge.activity import current
    if current():
        try:return run_streaming(args,timeout,lambda line:None,cwd=cwd,env=env,input_text=input_text,sensitive_input=True)
        except ToolError as exc:
            if 'timed out' in str(exc):raise TransientError(str(exc)) from exc
            raise
    from guideforge.platform_utils import process_group_options, process_tree_command, kill_process_group
    if not isinstance(args, list) or not args or timeout <= 0:
        raise ValueError("Provide a nonempty argument list and a positive timeout")
    from guideforge.platform_utils import executable_arguments
    args=executable_arguments(args)
    try:
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace", cwd=cwd, env=env, **process_group_options()) as process:
            try:
                stdout, stderr = process.communicate(input=input_text, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                cleanup_error: Exception | None = None
                try:
                    command = process_tree_command(process.pid)
                    if command:
                        run_command(command, timeout=10)
                    else:
                        kill_process_group(process.pid)
                except (ToolError, OSError) as error:
                    cleanup_error = error
                finally:
                    if process.poll() is None:
                        process.kill()
                    try:
                        process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        if process.stdout:
                            process.stdout.close()
                        if process.stderr:
                            process.stderr.close()
                detail = "process tree terminated" if cleanup_error is None else "process tree termination failed; parent terminated"
                raise TransientError(f"External tool {Path(args[0]).name} timed out after {timeout} seconds; {detail}") from (cleanup_error or exc)
            return subprocess.CompletedProcess(args, process.returncode, stdout, stderr)
    except OSError as exc:
        raise ToolError(f"External tool {Path(args[0]).name} could not start (errno {exc.errno})") from exc


def run_streaming(args: list[str], timeout: int | float, on_line: Callable[[str],None], *, cwd: Path | None = None,env: dict[str,str] | None = None,input_text: str | None = None,sensitive_input: bool = False) -> subprocess.CompletedProcess[str]:
    """Stream both captured UTF-8 pipes without blocking the timeout monitor."""
    import queue
    import threading
    import time
    from guideforge.platform_utils import executable_arguments,process_group_options,process_tree_command,kill_process_group
    if not isinstance(args,list) or not args or timeout<=0:
        raise ValueError('Provide a nonempty argument list and a positive timeout')
    original_tag=Path(args[0]).stem.lower()
    args=executable_arguments(args)
    messages: queue.Queue[tuple[str,str | None]]=queue.Queue()
    output: dict[str,list[str]]={'stdout':[],'stderr':[]}
    from guideforge.terminal import tool_line
    tag=original_tag;last_progress: dict[str,float]={}
    protected=[value for value in (input_text or '').splitlines() if value.strip()]
    def terminal(kind: str,line: str) -> None:
        value=line
        if sensitive_input:
            for fragment in protected:
                if fragment in value:value=value.replace(fragment,'[prompt omitted]')
        is_progress=bool(__import__('re').search(r'\d+(?:\.\d+)?%|frame=|time=|Rendered\s+\d',value))
        if is_progress and time.monotonic()-last_progress.get(kind,0)<.25:return
        if is_progress:last_progress[kind]=time.monotonic()
        tool_line(tag+(':'+('out' if kind=='stdout' else 'err')),value,progress=is_progress)
    def reader(stream: TextIO,kind: str) -> None:
        pending=[]
        try:
            while True:
                char=stream.read(1)
                if not char:break
                if char in '\r\n':
                    if pending:messages.put((kind,''.join(pending)));pending=[]
                else:pending.append(char)
            if pending:messages.put((kind,''.join(pending)))
        finally:messages.put((kind,None))
    try:
        with subprocess.Popen(args,stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8',errors='replace',cwd=cwd,env=env,**process_group_options()) as process:
            threads=[threading.Thread(target=reader,args=(stream,kind),daemon=True) for kind,stream in [('stdout',process.stdout),('stderr',process.stderr)]]
            for thread in threads:thread.start()
            if input_text is not None:
                def send_input() -> None:
                    try:process.stdin.write(input_text);process.stdin.close()
                    except (OSError,ValueError):pass
                threading.Thread(target=send_input,daemon=True).start()
            deadline=time.monotonic()+timeout;closed=0
            try:
                while closed<2 or process.poll() is None:
                    remaining=deadline-time.monotonic()
                    if remaining<=0:raise TimeoutError
                    try:kind,line=messages.get(timeout=min(0.1,remaining))
                    except queue.Empty:continue
                    if line is None:closed+=1
                    else:
                        output[kind].append(line)
                        terminal(kind,line)
                        on_line(line)
            except BaseException as exc:
                try:
                    command=process_tree_command(process.pid)
                    if command:run_command(command,timeout=10)
                    else:kill_process_group(process.pid)
                finally:
                    if process.poll() is None:process.kill()
                    process.wait(timeout=5)
                    for thread in threads:thread.join(timeout=5)
                if isinstance(exc,TimeoutError):raise ToolError(f'External tool {Path(args[0]).name} timed out after {timeout} seconds; process tree terminated') from exc
                raise
            for thread in threads:thread.join(timeout=5)
            return subprocess.CompletedProcess(args,process.returncode,'\n'.join(output['stdout']),'\n'.join(output['stderr']))
    except OSError as exc:
        raise ToolError(f'External tool {Path(args[0]).name} could not start (errno {exc.errno})') from exc


from contextlib import contextmanager
from collections.abc import Iterator

@contextmanager
def background_child(args: list[str], *, timeout: int) -> Iterator[None]:
    """A bounded, captured helper process whose lifetime follows its owner context."""
    import tempfile
    import threading
    from guideforge.platform_utils import process_group_options
    with tempfile.TemporaryFile(mode='w+',encoding='utf-8') as capture:
        with subprocess.Popen(args,stdout=capture,stderr=capture,encoding='utf-8',**process_group_options()) as child:
            timer=threading.Timer(timeout,child.terminate);timer.daemon=True;timer.start()
            try:yield
            finally:
                timer.cancel()
                if child.poll() is None:child.terminate()
                try:child.wait(timeout=5)
                except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)


def launch_detached(args: list[str], *, cwd: Path, output: Path, options: dict[str,object]) -> int:
    """Explicit long-lived bot restart; stdout/stderr are captured in a UTF-8 log."""
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('a',encoding='utf-8') as capture:
        process=subprocess.Popen(args,cwd=cwd,stdin=subprocess.DEVNULL,stdout=capture,stderr=capture,encoding='utf-8',**options)
    return process.pid
