"""Pure diagnostic parsers and the final-file quality report."""
import json
import math
import re
import shutil
from fractions import Fraction
from pathlib import Path
from typing import Any
from PIL import Image, ImageStat
from guideforge.core.context import JobContext
from guideforge.core.stage import StageResult
from guideforge.media import tool, extract_frame
from guideforge.part4_artifacts import stage_json
from guideforge.platform_utils import atomic_text
from guideforge.subprocess_utils import run_command

NUMBER=r'[-+]?(?:\d+(?:\.\d+)?|inf)'

def parse_loudness(text: str) -> dict[str,float]:
    summary=text.rsplit('Summary:',1)[-1]
    integrated=re.search(r'Integrated loudness:.*?I:\s*('+NUMBER+r')\s*LUFS',summary,re.S)
    peak=re.search(r'True peak:.*?Peak:\s*('+NUMBER+r')\s*dBFS',summary,re.S)
    if not integrated or not peak:raise ValueError('Missing ebur128 Summary loudness/true peak')
    return {'integrated_lufs':float(integrated[1]),'true_peak_db':float(peak[1])}

def parse_periods(text: str, kind: str) -> list[dict[str,float]]:
    if kind not in {'silence','black','freeze'}:raise ValueError('Unknown detector')
    prefix='lavfi.freezedetect.freeze_' if kind=='freeze' else kind+'_'
    starts=[float(v) for v in re.findall(re.escape(prefix+'start')+r'\s*[:=]\s*('+NUMBER+')',text)]
    ends=[float(v) for v in re.findall(re.escape(prefix+'end')+r'\s*[:=]\s*('+NUMBER+')',text)]
    return [{'start':value,**({'end':ends[i]} if i<len(ends) else {})} for i,value in enumerate(starts)]

def loudness_severity(measured: float, target: float, tolerance: float, fail: float) -> str:
    delta=abs(measured-target)
    return 'ok' if delta<=tolerance else 'warn' if delta<=fail else 'error'

def duration_severity(delta: float) -> str:
    return 'ok' if abs(delta)<=.1+1e-9 else 'warn' if abs(delta)<=.25+1e-9 else 'error'

def flatness(path: Path) -> float:
    with Image.open(path) as image:return ImageStat.Stat(image.convert('L')).stddev[0]

def measure_loudness(path: Path) -> dict[str,float]:
    return parse_loudness(run_command([tool('ffmpeg'),'-i',str(path),'-af','ebur128=peak=true','-f','null','-'],timeout=300).stderr)

def run_checks(ctx: JobContext) -> StageResult:
    folder=ctx.stage_dir('qc');render=ctx.previous('render');video=ctx.stage_dir('render')/render.files['video'];checks=[];files={'json':'qc.json','summary':'qc.md'}
    def add(name: str, severity: str, message: str, **values: Any) -> None:
        checks.append({'name':name,'severity':severity,'values':values,'message':message})
    if render.status=='skipped':
        add('render','warn','QC media checks skipped: fake render is not playable')
    else:
        result=run_command([tool('ffprobe'),'-v','error','-show_streams','-show_format','-of','json',str(video)],timeout=60)
        payload=json.loads(result.stdout);streams=payload['streams'];v=next((s for s in streams if s['codec_type']=='video'),{});a=next((s for s in streams if s['codec_type']=='audio'),{})
        dims=getattr(ctx.config.video,ctx.config.video.formats[0]);expected={'codec_name':'h264','pix_fmt':'yuv420p','width':round(dims.width*ctx.render_scale),'height':round(dims.height*ctx.render_scale)}
        for key,value in expected.items():add('video_'+key,'ok' if v.get(key)==value else 'error',f'Video {key}: {v.get(key)} (expected {value})',actual=v.get(key),expected=value)
        fps=float(Fraction(v.get('r_frame_rate','0/1')))
        add('fps','ok' if abs(fps-ctx.config.video.fps)<.001 else 'error',f'Frame rate {fps:g}',fps=fps)
        for key,value in {'codec_name':'aac','channels':2,'sample_rate':str(ctx.config.audio.sample_rate)}.items():add('audio_'+key,'ok' if a.get(key)==value else 'error',f'Audio {key}: {a.get(key)} (expected {value})',actual=a.get(key),expected=value)
        duration=float(payload['format']['duration']);timeline=stage_json(ctx,'voice','timeline');expected_seconds=timeline['duration_ms']/1000
        add('duration',duration_severity(duration-expected_seconds),f'Duration {duration:.3f}s; timeline {expected_seconds:.3f}s',duration=duration,timeline=expected_seconds)
        add('maximum_duration','error' if duration>ctx.config.video.max_seconds else 'ok','Video maximum duration',duration=duration,maximum=ctx.config.video.max_seconds)
        add('minimum_duration','warn' if duration<ctx.config.qc.min_seconds else 'ok','Video minimum duration',duration=duration,minimum=ctx.config.qc.min_seconds)
        fake=ctx.config.providers.tts=='fake'
        if fake:add('loudness','ok','Loudness checks skipped: silent fake narration',skipped=True)
        else:
            before=measure_loudness(video);after=before;fixed=False
            if ctx.config.qc.auto_gain_fix and abs(before['integrated_lufs']-ctx.config.audio.target_lufs)>ctx.config.qc.loudness_tolerance_lu:
                from guideforge.audio_mix import build_mix,mux_final
                correction=ctx.config.audio.target_lufs-before['integrated_lufs']
                if math.isfinite(correction):
                    build_mix(ctx,correction);mux_final(ctx.stage_dir('render'),ctx.config.audio);after=measure_loudness(video);fixed=True
                    ctx.logger.info('Audio auto gain fix: before=%s correction=%s after=%s',before,correction,after)
            add('loudness',loudness_severity(after['integrated_lufs'],ctx.config.audio.target_lufs,ctx.config.qc.loudness_tolerance_lu,ctx.config.qc.loudness_fail_lu),'Integrated loudness',before=before,after=after,auto_gain_fix=fixed)
            add('true_peak','warn' if after['true_peak_db']>ctx.config.qc.max_true_peak_db else 'ok','True peak',measured=after['true_peak_db'],maximum=ctx.config.qc.max_true_peak_db)
        narration=ctx.stage_dir('voice')/ctx.previous('voice').files['audio']
        detectors=[('silence',narration,'-af',f'silencedetect=noise=-40dB:d={ctx.config.qc.silence_warn_sec}'),('black',video,'-vf',f'blackdetect=d={ctx.config.qc.black_min_sec}:pix_th=0.10'),('freeze',video,'-vf',f'freezedetect=n=-60dB:d={ctx.config.qc.freeze_min_sec}')]
        for kind,media,flag,filter_text in detectors:
            periods=parse_periods(run_command([tool('ffmpeg'),'-i',str(media),flag,filter_text,'-f','null','-'],timeout=300).stderr,kind)
            add(kind,'warn' if periods else 'ok',f'{kind.capitalize()} periods: {len(periods)}',periods=periods)
        first=folder/'first_frame.jpg';extract_frame(video,min(.1,duration/2),first);std=flatness(first);files['first_frame']='first_frame.jpg';add('first_frame','warn' if std<3 else 'ok','First frame variation',std=std)
        words=stage_json(ctx,'voice','words');first_ms=words[0]['start_ms'] if words else None
        add('hook_speed','ok' if first_ms is not None and first_ms<=ctx.config.qc.max_first_word_ms else 'warn','First spoken word timing',first_word_ms=first_ms)
        for name,relative in render.files.items():
            if name.startswith('still_'):
                std=flatness(ctx.stage_dir('render')/relative);add(name,'warn' if std<3 else 'ok',f'{name}: frame variation',std=std)
        manifest=stage_json(ctx,'render','manifest');scenes=timeline['scenes'];fps=manifest['fps']
        first_scene=manifest['scenes'][0];headlines=first_scene['text_stack'];appear=max([item.get('appear_f',0) for item in headlines[:1]] or [0])/fps
        cover_times=[max(.1,appear+1/fps), (scenes[min(1,len(scenes)-1)]['start_ms']+scenes[min(1,len(scenes)-1)]['end_ms'])/2000,(scenes[-1]['start_ms']+scenes[-1]['end_ms'])/2000]
        for index,timestamp in enumerate(cover_times,1):
            relative=f'covers/cover_{index}.jpg';extract_frame(video,min(duration-.05,timestamp),folder/relative);files[f'cover_{index}']=relative
        frames=[]
        for index in range(8):
            timestamp=(duration-.1)*index/7;relative=f'review_frames/frame_{index+1:02}.jpg';path=folder/relative;extract_frame(video,timestamp,path)
            with Image.open(path) as image:
                image.resize((540,round(image.height*540/image.width))).save(path,quality=90)
            frames.append((timestamp,path));files[f'review_{index+1}']=relative
        from guideforge.contact_sheets import build_sheets
        sheets=build_sheets(frames,folder/'sheets',4,2,2160);shutil.copyfile(sheets[0],folder/'review_sheet.jpg');files['sheet']='review_sheet.jpg'
    for stage in ('render','voice','visuals'):
        for warning in ctx.previous(stage).warnings:add(stage+'_warning','warn',warning)
    status='fail' if any(c['severity']=='error' for c in checks) else 'warn' if any(c['severity']=='warn' for c in checks) else 'pass'
    data={'status':status,'checks':checks}
    def safe(value: Any) -> Any:
        if isinstance(value,float) and not math.isfinite(value):return None
        if isinstance(value,dict):return {key:safe(item) for key,item in value.items()}
        if isinstance(value,list):return [safe(item) for item in value]
        return value
    data=safe(data)
    atomic_text(folder/'qc.json',json.dumps(data,indent=2,allow_nan=False))
    lines=['# Quality control','',f'Status: {status}','','| Check | Severity | Message | Values |','| --- | --- | --- | --- |']
    lines += ['| '+' | '.join(str(v).replace('|','/').replace('\n',' ') for v in (c['name'],c['severity'],c['message'],json.dumps(c['values'])))+' |' for c in checks]
    atomic_text(folder/'qc.md','\n'.join(lines)+'\n')
    return StageResult(data=data,files=files,warnings=[c['message'] for c in checks if c['severity']=='warn'])
