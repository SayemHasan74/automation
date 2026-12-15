"""Stage 07: cached beat speech, aligned captions and a contiguous real timeline."""
import hashlib
import json
import math
import shutil
import wave
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4
from guideforge.align import expand_pronunciation,match_coverage,align_words,to_script_words,normalize_token,whisper_words
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage,StageResult
from guideforge.errors import TTSError,ValidationFailure
from guideforge.part4_artifacts import stage_json,read_json
from guideforge.paths import sanitize_name
from guideforge.pcm import read_wave,write_wave,duration_ms,trim_wave,concatenate,scene_timeline
from guideforge.platform_utils import atomic_text,atomic_bytes
from guideforge.providers.base import Word


def voice_settings(config: object, style: dict) -> dict[str,str]:
    override=style.get('voice.json',{})
    return {key:override.get(key) or getattr(config.tts,key) for key in ('voice','rate','pitch','volume')}


def cache_key(provider: str, settings: dict[str,str], spoken: str) -> str:
    values=[provider,*(settings[key] for key in ('voice','rate','pitch','volume')),spoken]
    return hashlib.sha256(json.dumps(values,ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()


def register(registry: StageRegistry) -> None:
    @registry.register
    class VoiceStage(Stage):
        name='voice'
        order=7
        version='3'
        reads=['script','scene_plan']
        uses_style=True
        uses_llm=False
        config_keys=('providers.tts','tts','video.max_seconds','video.target_seconds','scene_plan.min_scene_sec','providers.transcribe','transcribe')

        def run(self, ctx: JobContext) -> StageResult:
            script=stage_json(ctx,'script','json');plan=stage_json(ctx,'scene_plan','json')
            settings=voice_settings(ctx.config,ctx.style);cfg=ctx.config.tts
            override=ctx.job_dir/'voice_override.json'
            if override.is_file():settings.update(read_json(override))
            folder=ctx.stage_dir(self.name);cache=ctx.job_dir.parent.parent/'cache/tts';cache.mkdir(parents=True,exist_ok=True)
            beat_folder=folder/'beats';beat_folder.mkdir(exist_ok=True)
            clips=[];local_words={};methods={};warnings=[];hits=0;files={};used_names=set()
            full_text=' '.join(beat['text'].strip() for beat in script['beats'])
            continuous_beat={'id':'continuous','text':full_text}
            for part_index,beat in enumerate([continuous_beat],1):
                ctx.progress(i=part_index,n=1)
                spoken,expected=expand_pronunciation(beat['text'],ctx.style.get('pronunciation.json',{}))
                key=cache_key(ctx.config.providers.tts,settings,spoken)
                audio_path=cache/f'{key}.wav';metadata=cache/f'{key}.json'
                cached=None
                if audio_path.is_file() and metadata.is_file():
                    try:
                        frames,sample_rate=read_wave(audio_path)
                        candidate=read_json(metadata)
                        parsed=[Word(**word) for word in candidate['words']]
                        if any(not isinstance(word.word,str) or not isinstance(word.start_ms,int) or not isinstance(word.end_ms,int) for word in parsed):raise ValueError('Invalid cached word timings')
                        if sample_rate==cfg.sample_rate and candidate['sample_rate']==sample_rate and candidate['duration_ms']==duration_ms(frames,sample_rate):cached=candidate
                    except (OSError,ValueError,TTSError,wave.Error,EOFError,KeyError,TypeError):pass
                if cached is None:
                    metadata.unlink(missing_ok=True)
                    temp=cache/f'{key}.{uuid4().hex}.wav'
                    try:
                        result=ctx.providers['tts'].synthesize(spoken,temp,**settings)
                        frames,sample_rate=read_wave(result.audio_path)
                        if sample_rate!=cfg.sample_rate:raise TTSError('TTS returned a sample rate different from tts.sample_rate')
                        atomic_bytes(audio_path,result.audio_path.read_bytes())
                        cached={'words':[asdict(word) for word in result.words],'duration_ms':duration_ms(frames,sample_rate),'sample_rate':sample_rate}
                        atomic_text(metadata,json.dumps(cached,indent=2,ensure_ascii=False))
                    finally:temp.unlink(missing_ok=True)
                else:hits+=1
                timed=[Word(**word) for word in cached['words']]
                length=duration_ms(frames,cfg.sample_rate)
                method='provider'
                if not timed or match_coverage(expected,timed)<0.6:
                    method='estimated'
                    if cfg.align_fallback:
                        try:
                            fallback=whisper_words(audio_path,ctx.config.app.language,transcriber=ctx.providers['transcribe'])
                            if fallback and match_coverage(expected,fallback)>=0.6:timed=fallback;method='whisper'
                            else:timed=[]
                        except Exception as exc:
                            warnings.append(f"Whisper alignment unavailable for {beat['id']}: {exc}");timed=[]
                    else:timed=[]
                    if method=='estimated':warnings.append(f"{beat['id']}: word timings estimated")
                aligned=align_words(expected,timed,duration_ms=length)
                words=to_script_words(expected,aligned,beat['text'].split())
                trimmed,removed=trim_wave(frames,cfg.sample_rate);trimmed_ms=duration_ms(trimmed,cfg.sample_rate)
                previous_end=0
                for index,word in enumerate(words):
                    word['start_ms']=max(previous_end,min(max(0,word['start_ms']-removed),trimmed_ms-(len(words)-index)))
                    word['end_ms']=max(word['start_ms']+1,min(trimmed_ms-(len(words)-index-1),word['end_ms']-removed))
                    previous_end=word['end_ms']
                name=sanitize_name(beat['id'])
                if name in used_names:raise ValidationFailure(['Beat ids collide after path sanitizing'])
                used_names.add(name);path=beat_folder/f'{name}.wav';write_wave(path,trimmed,cfg.sample_rate)
                files[f"beat_{beat['id']}"]=path.relative_to(folder).as_posix()
                clips.append((beat['id'],trimmed));local_words[beat['id']]=words;methods[beat['id']]=method
            frames,_,_=concatenate(clips,cfg.sample_rate,cfg.lead_in_ms,0,cfg.tail_ms,'continuous')
            # Preserve one uninterrupted waveform; derive beat boundaries from aligned words.
            aligned_words=local_words.pop('continuous');method=methods.pop('continuous')
            beats=[];gaps={};offset=0
            for item in script['beats']:
                count=len(item['text'].split());selected=aligned_words[offset:offset+count]
                if len(selected)!=count or not selected:raise ValidationFailure(['Could not align continuous narration to script beats'])
                start=cfg.lead_in_ms+selected[0]['start_ms'];end=cfg.lead_in_ms+selected[-1]['end_ms']
                beats.append({'id':item['id'],'start_ms':start,'end_ms':end});gaps[item['id']]=0
                local_words[item['id']]=[{**word,'start_ms':cfg.lead_in_ms+word['start_ms']-start,'end_ms':cfg.lead_in_ms+word['end_ms']-start} for word in selected]
                methods[item['id']]=method;offset+=count
            if offset!=len(aligned_words):raise ValidationFailure(['Continuous narration word alignment does not match the script'])
            total=duration_ms(frames,cfg.sample_rate)
            if total>ctx.config.video.max_seconds*1000:
                raise ValidationFailure([f'video.max_seconds={ctx.config.video.max_seconds} exceeded: narration is {total/1000:.2f}s; shorten the script'])
            if total<8000:warnings.append('Narration is shorter than 8 seconds')
            if total>ctx.config.video.target_seconds*1300:warnings.append('Narration exceeds video.target_seconds times 1.3')
            scenes,timeline_warnings=scene_timeline(plan['scenes'],beats,gaps,total,ctx.config.scene_plan.min_scene_sec);warnings.extend(timeline_warnings)
            scene_by_beat={identity:scene['id'] for scene in scenes for identity in scene['beat_ids']}
            lookup={beat['id']:beat for beat in script['beats']};words=[]
            for beat in beats:
                emphasis={normalize_token(word) for word in lookup[beat['id']]['emphasis_words']}
                for word in local_words[beat['id']]:
                    words.append({**word,'start_ms':word['start_ms']+beat['start_ms'],'end_ms':word['end_ms']+beat['start_ms'],'beat_id':beat['id'],'scene_id':scene_by_beat[beat['id']],'emphasis':normalize_token(word['word']) in emphasis})
            write_wave(folder/'narration.wav',frames,cfg.sample_rate)
            timeline={'duration_ms':total,'sample_rate':cfg.sample_rate,'beats':beats,'scenes':scenes}
            info={'provider':ctx.config.providers.tts,**settings,'align_method':methods,'cache_hits':hits}
            for filename,data in [('words.json',words),('timeline.json',timeline),('voice.json',info)]:
                atomic_text(folder/filename,json.dumps(data,indent=2,ensure_ascii=False))
            lines=['# Voice','',f'Duration: {total/1000:.3f} seconds',f"Voice: {settings['voice']} ({ctx.config.providers.tts})",f'Cache hits: {hits}','']
            lines.extend(f"- {beat['id']}: {beat['start_ms']}–{beat['end_ms']} ms [{methods[beat['id']]}] {lookup[beat['id']]['text']}" for beat in beats)
            lines.extend(['',*('- Warning: '+warning for warning in warnings)])
            atomic_text(folder/'voice.md','\n'.join(lines)+'\n')
            files.update({'audio':'narration.wav','words':'words.json','timeline':'timeline.json','json':'voice.json','summary':'voice.md'})
            counts={method:list(methods.values()).count(method) for method in ('provider','whisper','estimated')}
            return StageResult(data={'duration_ms':total,'voice':settings['voice'],'align_methods':counts,'warnings':warnings,'words':words},files=files,warnings=warnings)
