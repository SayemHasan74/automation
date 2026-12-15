"""Append-only UTF-8 terminal history addressed by byte offsets."""
import logging
import re
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any
from filelock import FileLock
from guideforge.config import Config,get_config,redact


def clean(text: str) -> str:
    text=str(redact(text));text=re.sub(r'(?i)(authorization\s*[:=]\s*(?:bearer|basic)\s+)\S+',r'\1***',text)
    text=re.sub(r'(?i)((?:api[_-]?key|token|password|secret)\s*[:=]\s*)["\']?[^\s"\',}]+',r'\1***',text)
    return text


def strip_ansi(text: str) -> str:return re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',text)


def write(path: Path,source: str,text: str, *, config: Config | None = None,level: str = 'info',progress: bool = False,marker: bool = False) -> list[dict]:
    config=config or get_config();path.parent.mkdir(parents=True,exist_ok=True);written=[]
    try:
        with FileLock(str(path)+'.lock',timeout=2):
            capped=path.exists() and path.stat().st_size>config.dashboard.terminal_max_mb*1024*1024;notice=path.with_suffix('.capped')
            if capped and not notice.exists():
                notice.touch();text='Terminal size limit reached; progress and debug output are now omitted.\n'+text
            elif capped and (progress or level=='debug') and level not in {'warning','error'} and not marker:return []
            with path.open('ab') as stream:
                for line in text.replace('\r','\n').splitlines():
                    offset=stream.tell();stamp=datetime.now().astimezone().isoformat(timespec='milliseconds');value=f'{stamp} [{source}] {clean(line)}\n';stream.write(value.encode('utf-8'));written.append({'id':offset,'line':value.rstrip('\n')})
        from guideforge.activity import current
        runtime=current()
        from guideforge.paths import ensure_data
        expected=ensure_data(runtime.config,runtime.root)/('jobs/'+runtime.job_id+'/terminal.log' if runtime.job_id else 'logs/app.log') if runtime else None
        if runtime and path.resolve()==expected.resolve():
            if runtime.terminal_ring is None:runtime.terminal_ring=deque(maxlen=config.dashboard.terminal_ring_lines)
            with runtime.ring_lock:runtime.terminal_ring.extend(written)
    except OSError:pass
    return written


def lines(path: Path,after: int = -1,limit: int = 2000,plain: bool = False) -> list[dict]:
    if not path.is_file():return []
    result=[]
    with path.open('rb') as stream:
        if after>=0:
            stream.seek(min(after,path.stat().st_size));stream.readline()
        while len(result)<max(1,min(limit,10000)):
            offset=stream.tell();raw=stream.readline()
            if not raw or not raw.endswith(b'\n'):break
            value=raw.decode('utf-8',errors='replace').rstrip('\r\n');result.append({'id':offset,'line':strip_ansi(value) if plain else value})
    return result


def tool_line(source: str,line: str, *, progress: bool = False) -> None:
    from guideforge.activity import current
    runtime=current()
    if not runtime:return
    from guideforge.paths import ensure_data
    path=ensure_data(runtime.config,runtime.root)/('jobs/'+runtime.job_id+'/terminal.log' if runtime.job_id else 'logs/app.log')
    write(path,source,line,config=runtime.config,progress=progress,level='error' if re.search(r'error|failed|exception',line,re.I) else 'info')

class TerminalHandler(logging.Handler):
    def __init__(self,path: Path,config: Config | None = None) -> None:super().__init__();self.path=path;self.config=config
    def emit(self,record: logging.LogRecord) -> None:
        write(self.path,'app',self.format(record),config=self.config,level=record.levelname.lower(),marker=record.levelno>=logging.WARNING)


def lines_before(path: Path,before: int,limit: int = 1000) -> list[dict]:
    """Read the bounded chunk immediately preceding a durable byte offset."""
    from collections import deque
    if before<0:raise ValueError('The byte offset must be zero or greater')
    result: deque[dict] = deque(maxlen=max(1,min(limit,3000)))
    if not path.is_file():return []
    with path.open('rb') as stream:
        while stream.tell()<before:
            offset=stream.tell();raw=stream.readline()
            if not raw or not raw.endswith(b'\n'):break
            result.append({'id':offset,'line':raw.decode('utf-8',errors='replace').rstrip('\r\n')})
    return list(result)
