"""Lightweight track analysis and deterministic, repeat-aware music choice."""
import hashlib
import json
import math
import random
import tempfile
import wave
from pathlib import Path
from typing import Any
import numpy as np
from guideforge.config import Config,get_config
from guideforge.paths import repo_root,sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.subprocess_utils import run_command
from guideforge.media import tool
from guideforge.qc import parse_loudness
from guideforge.errors import GuideForgeError


def estimate_tempo(samples: np.ndarray,sample_rate: int = 11025) -> dict:
    block=max(1,round(sample_rate*.02));length=len(samples)//block
    if length<4:return {'bpm':60.0,'onset_density':0.0}
    energy=np.sqrt(np.mean(samples[:length*block].reshape(length,block).astype(float)**2,axis=1));onset=np.maximum(0,np.diff(energy));threshold=float(onset.mean()+onset.std());density=float(np.count_nonzero(onset>threshold)/(len(samples)/sample_rate))
    centered=onset-onset.mean();correlation=np.correlate(centered,centered,mode='full')[len(centered)-1:];low=max(1,round(60/(180*.02)));high=min(len(correlation)-1,round(60/(60*.02)))
    lag=low+int(np.argmax(correlation[low:high+1])) if high>=low and np.max(correlation)>0 else round(60/(60*.02));bpm=max(60,min(180,60/(lag*.02)))
    return {'bpm':round(bpm,2),'onset_density':density}


def analyze_music(file: Path, *, root: Path | None = None) -> dict:
    with tempfile.TemporaryDirectory(prefix='guideforge-music-') as temporary:
        pcm=Path(temporary)/'mono.wav';run_command([tool('ffmpeg'),'-y','-i',str(file),'-vn','-ar','11025','-ac','1','-c:a','pcm_s16le',str(pcm)],timeout=300)
        with wave.open(str(pcm),'rb') as stream:rate=stream.getframerate();samples=np.frombuffer(stream.readframes(stream.getnframes()),dtype='<i2').astype(float)/32768
    measured=run_command([tool('ffmpeg'),'-i',str(file),'-af','ebur128=peak=true','-f','null','-'],timeout=300).stderr;loudness=parse_loudness(measured)['integrated_lufs'];tempo=estimate_tempo(samples,rate);density=tempo['onset_density']
    energy='high' if loudness>-14 or density>3 else 'low' if loudness<-24 and density<1 else 'medium'
    from guideforge.motion_vocab import load_vocab
    moods=load_vocab(root)['music_moods'];preferred={'low':['calm','ambient'],'medium':['focused','calm'],'high':['energetic','tense']}[energy];suggestion=next((name for name in preferred if name in moods),next((name for name in moods if name!='none'),'none'))
    return {'file':file.name,'duration':round(len(samples)/rate,3),'integrated_loudness':loudness if math.isfinite(loudness) else None,**tempo,'energy':energy,'suggested_mood':suggestion}


def music_list(root: Path | None = None) -> list[dict]:
    root=root or repo_root();from guideforge.assets import music_inventory
    index=root/'assets/music/index.json';meta={row['file']:row for row in json.loads(index.read_text(encoding='utf-8'))} if index.exists() else {}
    return [{**meta.get(row['path'].name,{}),'file':row['path'].name,'moods':row['moods']} for row in music_inventory(root)]


def analyze_tracks(file: str | None = None, *, root: Path | None = None) -> list[dict]:
    root=root or repo_root();rows=music_list(root);found=False
    for row in rows:
        if file is None or row['file']==file:
            row.update(analyze_music(root/'assets/music'/row['file'],root=root));found=True
    if file and not found:raise GuideForgeError('No installed music track with that name')
    atomic_text(root/'assets/music/index.json',json.dumps(rows,indent=2,ensure_ascii=False)+'\n');return rows


def set_music_mood(file: str,mood: str, *, root: Path | None = None) -> list[dict]:
    root=root or repo_root();from guideforge.motion_vocab import load_vocab
    if mood not in load_vocab(root)['music_moods']:raise GuideForgeError('Unknown music mood')
    rows=music_list(root);row=next((r for r in rows if r['file']==file),None)
    if row is None:raise GuideForgeError('Unknown music file')
    row['moods']=[mood];atomic_text(root/'assets/music/index.json',json.dumps(rows,indent=2)+'\n');return rows


def select_music(job_id: str,mood: str,intensity: float,config: Config,root: Path,db: Any, *, override: str | None = None,reroll: int = 0) -> tuple[dict | None,list[str]]:
    if not config.music.enabled or override=='none' or (mood=='none' and not override):return None,[]
    rows=music_list(root);warnings=[];names={row['file'] for row in rows};specific=override if override in names else None;requested=override if override and not specific else mood
    desired='high' if intensity>=.7 else 'low' if intensity<.4 else 'medium'
    candidates=[row for row in rows if row['file']==specific] if specific else [row for row in rows if requested in row.get('moods',[])]
    if not candidates:
        candidates=rows[:];warnings.append(f'No music for mood {requested}; using the closest available energy' if rows else f'No music file for mood {requested}')
    if not candidates:return None,warnings
    recent=[row[0] for row in db.execute('SELECT track FROM music_used WHERE job_id!=? ORDER BY used_at DESC LIMIT ?',(job_id,config.audio.music_avoid_repeat_last))]
    fresh=[row for row in candidates if row['file'] not in recent]
    if fresh:candidates=fresh
    elif recent and not specific:warnings.append('All suitable tracks were recently used; repeat avoidance could not be satisfied')
    matched=[row for row in candidates if row.get('energy')==desired]
    if matched and not specific:candidates=matched
    previous=db.execute('SELECT track FROM music_used WHERE job_id=? ORDER BY used_at DESC LIMIT 1',(job_id,)).fetchone()
    if previous and not reroll and not override:
        existing=next((row for row in rows if row['file']==previous[0] and (requested in row.get('moods',[]) or any('No music for mood' in w for w in warnings))),None)
        if existing:candidates=[existing]
    candidates=sorted(candidates,key=lambda row:row['file']);seed=int(hashlib.sha256(job_id.encode('utf-8')).hexdigest()[:16],16);start=random.Random(seed).randrange(len(candidates));chosen=candidates[(start+reroll)%len(candidates)]
    from guideforge.db.repo import now
    with db:
        db.execute('DELETE FROM music_used WHERE job_id=?',(job_id,));db.execute('INSERT INTO music_used(job_id,track,used_at) VALUES (?,?,?)',(job_id,chosen['file'],now()))
    path=root/'assets/music'/chosen['file'];return {'file':path.relative_to(root/'assets').as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'mood':requested,'volume_db':config.music.volume_db,'energy':chosen.get('energy'),'reroll':reroll},warnings
