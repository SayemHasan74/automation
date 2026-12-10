"""Portable mono 16-bit PCM operations; concatenation never invokes ffmpeg."""
import math
import struct
import wave
from pathlib import Path
from guideforge.errors import TTSError,ValidationFailure


def read_wave(path: Path) -> tuple[bytes,int]:
    with wave.open(str(path),'rb') as audio:
        if audio.getnchannels()!=1 or audio.getsampwidth()!=2 or audio.getcomptype()!='NONE':
            raise TTSError('Expected mono 16-bit uncompressed WAV')
        return audio.readframes(audio.getnframes()),audio.getframerate()


def write_wave(path: Path, frames: bytes, sample_rate: int) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),'wb') as audio:
        audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(sample_rate);audio.writeframes(frames)


def duration_ms(frames: bytes, sample_rate: int) -> int:
    return round(len(frames)/2/sample_rate*1000)


def silence(milliseconds: int, sample_rate: int) -> bytes:
    return bytes(round(milliseconds*sample_rate/1000)*2)


def trim_silence(samples: list[int], sample_rate: int, *, threshold_db: float = -45, keep_ms: int = 40) -> tuple[list[int],int]:
    threshold=32767*10**(threshold_db/20)
    first=next((i for i,value in enumerate(samples) if abs(value)>threshold),None)
    if first is None: return list(samples),0
    last=len(samples)-1-next(i for i,value in enumerate(reversed(samples)) if abs(value)>threshold)
    pad=round(keep_ms*sample_rate/1000)
    start=max(0,first-pad);end=min(len(samples),last+1+pad)
    return samples[start:end],round(start*1000/sample_rate)


def trim_wave(frames: bytes, sample_rate: int) -> tuple[bytes,int]:
    samples=list(struct.unpack('<'+str(len(frames)//2)+'h',frames))
    trimmed,removed=trim_silence(samples,sample_rate)
    return struct.pack('<'+str(len(trimmed))+'h',*trimmed),removed


def concatenate(clips: list[tuple[str,bytes]], sample_rate: int, lead_ms: int, gap_ms: int, tail_ms: int, hook_id: str) -> tuple[bytes,list[dict[str,int | str]],dict[str,int]]:
    output=bytearray(silence(lead_ms,sample_rate));beats=[];gaps={}
    for index,(identity,frames) in enumerate(clips):
        gap=0 if index==0 else round(gap_ms/2) if clips[index-1][0]==hook_id else gap_ms
        gaps[identity]=gap
        output.extend(silence(gap,sample_rate))
        start=duration_ms(output,sample_rate)
        output.extend(frames)
        beats.append({'id':identity,'start_ms':start,'end_ms':duration_ms(output,sample_rate)})
    output.extend(silence(tail_ms,sample_rate))
    return bytes(output),beats,gaps


def scene_timeline(scenes: list[dict], beats: list[dict], gaps: dict[str,int], total_ms: int, minimum_sec: float) -> tuple[list[dict],list[str]]:
    lookup={beat['id']:beat for beat in beats}
    starts=[0]+[round(lookup[scene['beat_ids'][0]]['start_ms']-gaps[scene['beat_ids'][0]]/2) for scene in scenes[1:]]
    boundaries=starts+[total_ms]
    minimum=math.ceil(minimum_sec*1000);warnings=[]
    for index in range(len(scenes)):
        missing=minimum-(boundaries[index+1]-boundaries[index])
        if missing<=0: continue
        if index+1<len(scenes):
            slack=boundaries[index+2]-boundaries[index+1]-minimum
            take=min(missing,400,max(0,slack))
            boundaries[index+1]+=take
        else:
            slack=boundaries[index]-boundaries[index-1]-minimum if index else 0
            take=min(missing,400,max(0,slack))
            boundaries[index]-=take
        if take<missing:
            raise ValidationFailure([f"Scene {scenes[index]['id']} is too short for scene_plan.min_scene_sec={minimum_sec}; cannot borrow enough time without gaps or overlap"])
        warnings.append(f"Extended scene {scenes[index]['id']} by {take} ms")
    result=[{'id':scene['id'],'start_ms':boundaries[i],'end_ms':boundaries[i+1],'beat_ids':scene['beat_ids']} for i,scene in enumerate(scenes)]
    return result,warnings
