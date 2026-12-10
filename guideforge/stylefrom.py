"""Measure a reference video and create a new, content-free style profile."""
import json
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any
import jsonschema
from PIL import Image
from guideforge.config import Config,get_config
from guideforge.contact_sheets import build_sheets
from guideforge.core.context import JobContext
from guideforge.core.hashing import load_style
from guideforge.core.quota import Quota
from guideforge.db.connection import connect,migrate
from guideforge.errors import GuideForgeError
from guideforge.media import probe,extract_frame,tool
from guideforge.motion_vocab import load_vocab
from guideforge.part4_artifacts import draft_with_repair
from guideforge.paths import repo_root,ensure_data,sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt
from guideforge.providers.registry import get_provider
from guideforge.qc import measure_loudness
from guideforge.schemas import load_schema
from guideforge.subprocess_utils import run_command
from guideforge.urlnorm import normalize_source
from guideforge.logging_setup import setup_logging


def shot_measurements(cuts: list[float], duration: float) -> dict[str,Any]:
    if duration<=0:raise ValueError('Duration must be positive')
    cuts=sorted({value for value in cuts if 0<value<duration});bounds=[0,*cuts,duration];lengths=[b-a for a,b in zip(bounds,bounds[1:])]
    return {'duration_s':duration,'cut_times':cuts,'average_shot_seconds':statistics.mean(lengths),'median_shot_seconds':statistics.median(lengths),'cuts_per_minute':len(cuts)*60/duration}


def palette(frames: list[Path]) -> list[str]:
    counts: Counter=Counter()
    if not frames:return []
    samples=Image.new('RGB',(100,len(frames)*100))
    for index,path in enumerate(frames):
        with Image.open(path) as image:samples.paste(image.convert('RGB').resize((100,100)),(0,index*100))
    quantized=samples.quantize(colors=5);colors=quantized.getpalette()
    for count,index in quantized.getcolors() or []:counts[tuple(colors[index*3:index*3+3])]+=count
    return ['#'+''.join(f'{value:02X}' for value in color) for color,_ in counts.most_common(5)]


def clip_style(data: dict, defaults: dict, vocab: dict) -> dict:
    from copy import deepcopy
    result=deepcopy(defaults);visual=data.get('visual',{})
    for key in ('primary','accent','shadow'):
        color=visual.get('colors',{}).get(key,'')
        if re.fullmatch(r'#[0-9a-fA-F]{6}',color):result['colors'][key]=color
    captions=visual.get('captions',{});camera=visual.get('camera',{});transitions=visual.get('transitions',{})
    for dest,key,value,allowed in [(result['captions'],'style',captions.get('style'),vocab['caption_styles']),(result['captions'],'position',captions.get('position'),['lower_third','center','upper_third','bottom']),(result['camera'],'default_move',camera.get('default_move'),vocab['camera_moves']),(result['transitions'],'default',transitions.get('default'),vocab['transitions'])]:
        if value in allowed:dest[key]=value
    result['captions']['max_words_on_screen']=max(1,min(6,int(captions.get('max_words_on_screen',result['captions']['max_words_on_screen']))))
    result['captions']['highlight_current_word']=captions.get('highlight_current_word',result['captions']['highlight_current_word'])
    result['camera']['intensity']=max(0,min(1,float(camera.get('intensity',result['camera']['intensity']))))
    result['transitions']['duration_frames']=max(0,min(30,int(transitions.get('duration_frames',result['transitions']['duration_frames']))))
    rate=data.get('voice_rate','')
    rate=f'{max(-30,min(30,int(rate[:-1]))):+d}%' if re.fullmatch(r'[+-]\d{1,3}%',rate) else ''
    return {'visual':result,'rate':rate,'music_mood':data.get('music_mood') if data.get('music_mood') in vocab['music_moods'] else vocab['music_moods'][0]}


def unique_name(folder: Path, requested: str) -> str:
    base=re.sub(r'[^A-Za-z0-9_-]+','-',requested).strip('-_') or 'measured-style'
    if base=='default':base='default-2'
    name=base;number=2
    while (folder/name).exists():name=f'{base}-{number}';number+=1
    return name


def save_profile(data: dict, measurements: dict, *, root: Path, name: str | None = None) -> Path:
    defaults=json.loads((root/'style/visual.json').read_text(encoding='utf-8'));vocab=load_vocab(root);validated=clip_style(data,defaults,vocab)
    profiles=root/'style/profiles';profiles.mkdir(exist_ok=True);chosen=unique_name(profiles,name or data['profile_name']);folder=profiles/chosen;folder.mkdir()
    atomic_text(folder/'style_guide.md',data['style_guide_md'].rstrip()+'\n')
    atomic_text(folder/'visual.json',json.dumps(validated['visual'],indent=2)+'\n')
    atomic_text(folder/'voice.json',json.dumps({'rate':validated['rate']} if validated['rate'] else {},indent=2)+'\n')
    lines=['# Style extraction report','',data['summary'],'','## Measurements','',json.dumps(measurements,indent=2),'',f"Music mood: {validated['music_mood']}",'','## Unsupported effects','']
    for effect in data['unsupported_effects']:
        lines += [f"- {effect['effect']}: {effect['description']}",f"  To add one of these: tell Codex: 'Add this effect to the Remotion motion library: {effect['description']}' following docs/MOTION.md."]
    lines+=['','The profile contains measured style settings only; no footage, text or audio from the source video is stored or reused.','Temporary analysis media is held only in the ignored cache until the configured cleanup age.','',f'Use: python run.py make <url> --style {chosen}']
    atomic_text(folder/'STYLEFROM_REPORT.md','\n'.join(lines)+'\n');return folder


def stylefrom(source: str, name: str | None = None, *, config: Config | None = None, root: Path | None = None) -> Path:
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root);url,key,kind=normalize_source(source)
    folder=data/'cache/stylefrom'/sanitize_name(key);folder.mkdir(parents=True,exist_ok=True)
    db=connect(data/'guideforge.db');migrate(db);logger=setup_logging(data,folder)
    try:
        provider='localfile' if kind=='file' else config.providers.download
        kwargs={'config':config} if provider=='localfile' else {'config':config,'root':root,'logger':logger} if provider=='ytdlp' else {}
        download=get_provider('download',provider,**kwargs).fetch(url,folder)
        if provider=='fake':
            from guideforge.fixtures import style_extract
            defaults=json.loads((root/'style/visual.json').read_text(encoding='utf-8'))
            measurements={**shot_measurements([],min(config.video.target_seconds,config.stylefrom.max_seconds)),'fake':True,'palette':list(defaults['colors'].values()),'words_per_minute':None,'note':'Offline fixture; no source footage analysed.'}
            return save_profile(style_extract(defaults,load_vocab(root)),measurements,root=root,name=name)
        video=download.video_path;info=probe(video);duration=min(info['duration_s'],config.stylefrom.max_seconds)
        result=run_command([tool('ffmpeg'),'-i',str(video),'-t',str(duration),'-vf',f"select='gt(scene,{config.stylefrom.scene_threshold})',showinfo",'-an','-f','null','-'],timeout=config.stylefrom.max_seconds+120)
        cuts=[float(value) for value in re.findall(r'pts_time:([0-9.+eE-]+)',result.stderr)];measurements=shot_measurements(cuts,duration)
        count=config.stylefrom.max_frames;frames=[]
        for index in range(count):
            timestamp=(duration-.1)*index/max(1,count-1);path=folder/f'frame_{index+1:02}.jpg';extract_frame(video,max(0,timestamp),path);frames.append((max(0,timestamp),path))
        measurements['palette']=palette([path for _,path in frames]);measurements['words_per_minute']=None
        if info['has_audio']:
            audio=folder/'speech.wav';run_command([tool('ffmpeg'),'-y','-i',str(video),'-t',str(duration),'-vn','-ac','1','-ar','16000',str(audio)],timeout=180)
            try:
                kwargs={'config':config,'root':root,'logger':logger} if config.providers.transcribe=='faster_whisper' else {}
                transcript=get_provider('transcribe',config.providers.transcribe,**kwargs).transcribe(audio,config.app.language)
                measurements['words_per_minute']=len(transcript.words)*60/duration
            except Exception as exc:measurements['speech_note']=str(exc)
            # Measure only the analysed region, including for long downloaded sources.
            segment=folder/'analysis.mp4';run_command([tool('ffmpeg'),'-y','-i',str(video),'-t',str(duration),'-c','copy',str(segment)],timeout=180)
            measurements['loudness']=measure_loudness(segment)
            for k,v in measurements['loudness'].items():
                if not __import__('math').isfinite(v):measurements['loudness'][k]=None
        sheets=build_sheets(frames,folder/'sheets',config.understand.sheet_cols,config.understand.sheet_rows,config.llm.image_max_side)[:config.llm.max_images]
        style,_=load_style(root/'style',config.style.active)
        kwargs={'config':config,'root':root,'job_dir':folder,'quota':Quota(db,config)} if config.llm.provider=='codex_cli' else {}
        ctx=JobContext('stylefrom',folder,config,style,{'llm':get_provider('llm',config.llm.provider,**kwargs)},db,logger,root=root)
        vocab=load_vocab(root);schema=load_schema('style_extract')
        # Enum constraints sent to the model; defensive clipping also supports edited replies.
        schema['properties']['visual']['properties']['captions']['properties']['style']['enum']=vocab['caption_styles']
        schema['properties']['visual']['properties']['captions']['properties']['position']['enum']=['lower_third','center','upper_third','bottom']
        schema['properties']['visual']['properties']['camera']['properties']['default_move']['enum']=vocab['camera_moves']
        schema['properties']['visual']['properties']['transitions']['properties']['default']['enum']=vocab['transitions']
        schema['properties']['music_mood']['enum']=vocab['music_moods']
        prompt=render_prompt('style_extract',ctx,measurements_json=json.dumps(measurements),vocab_json=json.dumps(vocab))
        if config.llm.provider=='fake':
            from guideforge.fixtures import style_extract
            extracted=style_extract(style['visual.json'],vocab)
        else:
            # This service uses sheets; draft repair preserves the same image evidence.
            original_complete=ctx.complete
            def complete(task: str, text: str, **options: Any) -> Any:return original_complete(task,text,images=sheets,**options)
            ctx.complete=complete
            extracted=draft_with_repair(ctx,'style_extract',prompt,schema,lambda value:[e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(value)])
        return save_profile(extracted,measurements,root=root,name=name)
    finally:
        db.close()
        for handler in logger.handlers[:]:logger.removeHandler(handler);handler.close()
