"""Remotion's portable CLI boundary, progress parsing and strict media checks."""
import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Callable,Any
from guideforge.config import Config,get_config,redact
from guideforge.errors import RenderError,ToolError
from guideforge.paths import repo_root
from guideforge.subprocess_utils import run_command,run_streaming

@dataclass
class RenderRun:
    gl: str
    seconds: float
    warnings: list[str]


def find_node() -> str:
    executable=shutil.which('node')
    if not executable:raise RenderError('Node 20+ required; run the platform setup script')
    return executable


def cli_path(root: Path | None = None) -> Path:
    folder=(root or repo_root())/'remotion/node_modules/@remotion/cli'
    package=folder/'package.json'
    if not package.is_file():raise RenderError('Remotion is not installed: cd remotion and run npm ci')
    path=folder/json.loads(package.read_text(encoding='utf-8'))['bin']['remotion']
    if not path.is_file():raise RenderError('Remotion CLI missing: cd remotion and run npm ci')
    return path


def renderer_available(root: Path | None = None) -> bool:
    try:find_node();cli_path(root);return True
    except RenderError:return False


def concurrency(config: Config) -> int:
    return max(1,min(4,(os.cpu_count() or 1)//2)) if config.render.concurrency=='auto' else max(1,int(config.render.concurrency))


def command(kind: str,manifest: Path,public: Path,out: Path,scale: float,gl: str,config: Config,*,frames: tuple[int,int] | None = None,frame: int | None = None,root: Path | None = None,muted: bool = True) -> list[str]:
    args=[find_node(),str(cli_path(root)),kind,'src/index.ts','Video',str(out.resolve()),f'--props={manifest.resolve()}',f'--public-dir={public.resolve()}',f'--gl={gl}',f'--scale={scale}','--log=info']
    if kind=='render':
        args.extend([f'--concurrency={concurrency(config)}','--codec=h264',f'--crf={config.render.crf}','--pixel-format=yuv420p'])
        if muted:args.append('--muted')
        if frames:args.append(f'--frames={frames[0]}-{frames[1]}')
    else:
        args.append(f'--frame={frame or 0}')
        if out.suffix.lower() in {'.jpg','.jpeg'}:args.append('--image-format=jpeg')
    return args


def progress_fraction(line: str) -> float | None:
    match=re.search(r'Rendered\s+(\d+)\s*/\s*(\d+)',line,re.I)
    return min(1,int(match[1])/int(match[2])) if match and int(match[2]) else None


def _execute(kind: str,manifest: Path,public: Path,out: Path,scale: float,*,config: Config,root: Path | None = None,report: Callable[[str],None] | None = None,frames: tuple[int,int] | None = None,frame: int | None = None,muted: bool = True) -> RenderRun:
    root=root or repo_root();started=time.monotonic();warnings=[];last=0
    if report and kind=="render":report("Rendered 0%")
    out.parent.mkdir(parents=True,exist_ok=True)
    def on_line(line: str) -> None:
        nonlocal last
        progress=progress_fraction(line)
        if progress is not None and int(progress*10)>last:
            last=int(progress*10)
            if report and kind=="render":report(f'Rendered {int(progress*100)}%')
        if '[NO-EDGES]' in line:
            warning=line[line.index('[NO-EDGES]'):]
            if warning not in warnings:
                warnings.append(warning)
                if report:report(warning)
    for attempt,gl in enumerate([config.render.gl,config.render.fallback_gl]):
        args=command(kind,manifest,public,out,scale,gl,config,frames=frames,frame=frame,root=root,muted=muted)
        try:result=run_streaming(args,config.render.timeout_sec,on_line,cwd=root/'remotion')
        except ToolError as exc:raise RenderError(str(exc)) from exc
        if result.returncode==0:
            if not out.is_file():raise RenderError(f'Remotion succeeded but did not produce {out.name}')
            if attempt:warnings.append('rendered with software GL (slow)')
            if report and kind=='render':report('Rendered 100%')
            return RenderRun(gl,time.monotonic()-started,list(dict.fromkeys(warnings)))
        combined=result.stderr+'\n'+result.stdout
        if attempt==0 and re.search(r'\b(GL|WebGL|GPU|ANGLE|context lost|context creation)\b',combined,re.I):continue
        raise RenderError(str(redact('Remotion failed:\n'+'\n'.join(result.stderr.splitlines()[-40:]))))
    raise AssertionError('Unreachable GL retry')



def _text_execute(kind: str,manifest: Path,public: Path,out: Path,scale: float,**kwargs: Any) -> RenderRun:
    warnings=[];started=time.monotonic()
    for attempt in range(3):
        try:
            result=_execute(kind,manifest,public,out,scale,**kwargs)
            return RenderRun(result.gl,time.monotonic()-started,list(dict.fromkeys(warnings+result.warnings)))
        except RenderError as exc:
            if attempt==2 or not re.search(r'font|opentype|glyph|geometry|\btext\b|text3d|textstack',str(exc),re.I):raise
            data=json.loads(manifest.read_text(encoding='utf-8'))
            if attempt==0:
                data['style']['captions']['style']='flat';warning='text render fallback: captions rendered flat'
            else:
                data['style']['text3d']['flat']=True;warning='text render fallback: all text items rendered flat'
            from guideforge.platform_utils import atomic_text
            atomic_text(manifest,json.dumps(data,indent=2,ensure_ascii=False));warnings.append(warning)
            report=kwargs.get('report')
            if report:report(warning)
    raise AssertionError('Unreachable text fallback')

def probe_output(out: Path,manifest: dict[str,Any],*,scale: float = 1,frames: tuple[int,int] | None = None) -> dict[str,Any]:
    ffprobe=shutil.which('ffprobe')
    if not ffprobe:raise RenderError('ffprobe is required; run the platform setup script')
    payload=json.loads(run_command([ffprobe,'-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,nb_read_frames,duration:format=duration','-of','json',str(out)],timeout=60).stdout)
    try:
        stream=payload['streams'][0];count=int(stream['nb_read_frames']);fps=float(Fraction(stream['r_frame_rate']));duration=float(stream.get('duration') or payload['format']['duration'])
        size=[int(stream['width']),int(stream['height'])]
    except (KeyError,IndexError,ValueError,ZeroDivisionError) as exc:raise RenderError('ffprobe returned incomplete video metadata') from exc
    expected=frames[1]-frames[0]+1 if frames else manifest['duration_frames']
    target_size=[round(manifest['width']*scale),round(manifest['height']*scale)]
    if count!=expected or size!=target_size or abs(fps-manifest['fps'])>0.001 or abs(duration-expected/manifest['fps'])>1/manifest['fps']+1e-6:
        raise RenderError(f'Render output mismatch: frames {count}/{expected}, size {size}/{target_size}, fps {fps}/{manifest["fps"]}, duration {duration:.4f}')
    return {'frames':count,'duration':duration,'size':size,'fps':fps}


def render_video(manifest_path: Path,public_dir: Path,out_path: Path,scale: float = 1.0,frames: tuple[int,int] | None = None,muted: bool = True,*,config: Config | None = None,root: Path | None = None,report: Callable[[str],None] | None = None) -> RenderRun:
    cfg=config or get_config()
    result=_text_execute('render',manifest_path,public_dir,out_path,scale,config=cfg,root=root,report=report,frames=frames,muted=muted)
    probe_output(out_path,json.loads(manifest_path.read_text(encoding='utf-8')),scale=scale,frames=frames)
    return result


def render_still(manifest_path: Path,public_dir: Path,out_png: Path,frame: int,scale: float,*,config: Config | None = None,root: Path | None = None,report: Callable[[str],None] | None = None) -> RenderRun:
    return _text_execute('still',manifest_path,public_dir,out_png,scale,config=config or get_config(),root=root,report=report,frame=frame)
