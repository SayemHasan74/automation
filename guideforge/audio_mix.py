"""Deterministic ffmpeg audio graph and lossless-video final mux."""
import json
import math
import re
from pathlib import Path
from typing import Any
from guideforge.core.context import JobContext
from guideforge.media import probe, tool
from guideforge.part4_artifacts import stage_json
from guideforge.subprocess_utils import run_command


def mix_command(narration: Path, output: Path, duration: float, audio: Any, music: dict, sfx: list[dict], *, correction_db: float = 0, narrator_db: float = -20) -> list[str]:
    args=[tool('ffmpeg'),'-y','-i',str(narration)]
    filters=['[0:a]pan=stereo|c0=c0|c1=c0,asplit=2[voice][side]'];inputs=['[voice]'];index=1
    if music and Path(music['path']).is_file():
        args+=['-stream_loop','-1','-i',str(music['path'])]
        fade_in=min(duration,audio.music_fade_in_ms/1000);fade_out=min(duration,audio.music_fade_out_ms/1000)
        level=min(64,max(.015625,.05/(10**(narrator_db/20))*10**(abs(audio.duck_db)/(20*(1-1/8)))))
        filters += [f'[{index}:a]aformat=channel_layouts=stereo,atrim=duration={duration},volume={music.get("volume_db",0)}dB,afade=t=in:st=0:d={fade_in},afade=t=out:st={duration-fade_out}:d={fade_out}[music]',f'[music][side]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400:makeup=1:level_sc={level}[ducked]']
        inputs.append('[ducked]');index+=1
    else:filters.append('[side]anullsink')
    for effect in sfx:
        if not Path(effect['path']).is_file():continue
        args+=['-i',str(effect['path'])];delay=int(effect['start_ms'])
        filters.append(f'[{index}:a]aformat=channel_layouts=stereo,volume={effect.get("volume_db",0)}dB,adelay={delay}|{delay}[sfx{index}]');inputs.append(f'[sfx{index}]');index+=1
    filters.append(''.join(inputs)+f'amix=inputs={len(inputs)}:normalize=0,apad,atrim=duration={duration},volume={correction_db}dB,loudnorm=I={audio.target_lufs}:TP={audio.true_peak}:LRA=11[out]')
    return args+['-filter_complex',';'.join(filters),'-map','[out]','-ar',str(audio.sample_rate),'-ac','2','-c:a','pcm_s16le',str(output)]


def mux_final(folder: Path, audio: Any) -> Path:
    final=folder/'final.mp4'
    run_command([tool('ffmpeg'),'-y','-i',str(folder/'video_noaudio.mp4'),'-i',str(folder/'mix.wav'),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a',f'{audio.aac_kbps}k','-ar',str(audio.sample_rate),'-ac','2','-movflags','+faststart',str(final)],timeout=300)
    return final


def build_mix(ctx: JobContext, correction_db: float = 0) -> Path:
    from guideforge.activity import emit
    emit(ctx.job_id,'audio_mix',stage='render')
    folder=ctx.stage_dir('render');duration=probe(folder/'video_noaudio.mp4')['duration_s']
    visuals=stage_json(ctx,'visuals','json');timeline=stage_json(ctx,'voice','timeline')
    narration=ctx.stage_dir('voice')/ctx.previous('voice').files['audio']
    def asset(value: dict) -> dict:
        result=dict(value)
        path=result.get('path') or result.get('file')
        if path:result['path']=str(ctx.root/'assets'/path)
        return result
    overrides=ctx.job_dir/'audio_override.json';audio_options=json.loads(overrides.read_text(encoding='utf-8')) if overrides.exists() else {}
    job_file=ctx.job_dir/'job_overrides.json';job_options=json.loads(job_file.read_text(encoding='utf-8')) if job_file.exists() else {}
    plan=stage_json(ctx,'scene_plan','json')
    from guideforge.music import select_music
    chosen,warnings=select_music(ctx.job_id,plan.get('music_mood','none'),sum(s.get('camera',{}).get('intensity',.5) for s in plan['scenes'])/max(1,len(plan['scenes'])),ctx.config,ctx.root,ctx.db,override=job_options.get('music'),reroll=audio_options.get('music_reroll',0))
    music=asset((chosen or {}) if 'music_mood' in plan or job_options.get('music') else visuals.get('music') or {})
    if 'music_volume_db' in audio_options and music:music['volume_db']=audio_options['music_volume_db']
    if not music.get('path'):music={}
    times={scene['id']:scene['start_ms'] for scene in timeline['scenes']}
    effects=[{**asset(effect),'start_ms':times[effect['scene_id']]} for effect in visuals.get('sfx',[]) if effect.get('path') or effect.get('file')]
    if 'sfx_volume_db' in audio_options:
        for effect in effects:effect['volume_db']=audio_options['sfx_volume_db']
    from guideforge.platform_utils import atomic_text
    atomic_text(folder/'audio.json',json.dumps({'track':chosen.get('file') if chosen else None,'music_volume_db':music.get('volume_db'),'sfx_volume_db':audio_options.get('sfx_volume_db',ctx.config.sfx.volume_db),'warnings':warnings},indent=2))
    narrator_db=-20.0
    if music:
        measured=run_command([tool('ffmpeg'),'-i',str(narration),'-af','volumedetect','-f','null','-'],timeout=120).stderr
        found=re.search(r'mean_volume:\s*([-\d.]+) dB',measured)
        if found:narrator_db=float(found[1])
    output=folder/'mix.wav'
    run_command(mix_command(narration,output,duration,ctx.config.audio,music,effects,correction_db=correction_db,narrator_db=narrator_db),timeout=300)
    return output
