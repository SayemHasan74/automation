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


def style_from_inputs(name: str,inputs: list[str | Path], *, overwrite: bool = False,config: Config | None = None,root: Path | None = None) -> dict:
    """Extract a profile from owner screenshots, folders or an existing video input."""
    import tempfile
    import shutil
    import math
    from guideforge.owner_media import validate_image,IMAGE_EXTENSIONS
    from guideforge.palette import extract_palette,palette_colors,write_swatch
    config=config or get_config();root=root or repo_root();images=[];videos=[]
    if not name or re.fullmatch(r'[A-Za-z0-9_-]+',name) is None or name=='default':raise GuideForgeError('Choose a safe non-default profile name')
    for value in inputs:
        path=Path(value).expanduser()
        if path.is_dir():images.extend(sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS and p.is_file()))
        elif path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:images.append(path)
        else:videos.append(str(value))
    if not images and len(videos)==1:
        target=root/'style/profiles'/name
        if target.exists() and not overwrite:return {'profile':name,'path':str(target),'changed':False,'differences':{'incoming_video':True,'current_files':sorted(p.name for p in target.iterdir())},'message':'Profile already exists; use --overwrite after reviewing the differences.'}
        from guideforge.video_frames import extract_video_frames
        with tempfile.TemporaryDirectory(prefix='guideforge-style-video-') as temporary:
            folder=Path(temporary);clean,key,kind=normalize_source(videos[0])
            provider='localfile' if kind=='file' else config.providers.download
            kwargs={'config':config,'root':root} if provider=='ytdlp' else {'config':config} if provider=='localfile' else {}
            video=get_provider('download',provider,**kwargs).fetch(clean,folder/'source').video_path
            frames=extract_video_frames(video,folder/'frames',config=config,count=min(12,config.stylefrom.max_frames))
            result=style_from_inputs(name,[folder/'frames'/row['file'] for row in frames['frames']],overwrite=overwrite,config=config,root=root)
            result['warnings']=frames['warnings'];return result
    if videos:raise GuideForgeError('Use images/folders together, or one video source')
    if not images or len(images)>12:raise GuideForgeError('Provide one to twelve screenshots')
    for path in images:validate_image(path,config)
    target=root/'style/profiles'/name
    if target.exists() and not overwrite:
        return {'profile':name,'path':str(target),'changed':False,'differences':{'incoming_images':len(images),'current_files':sorted(p.name for p in target.iterdir())},'message':'Profile already exists. Compare its files and use --overwrite to replace them.'}
    with tempfile.TemporaryDirectory(prefix='guideforge-style-') as temporary:
        temp=Path(temporary);prepared=[]
        for index,path in enumerate(images,1):
            from PIL import ImageOps
            with Image.open(path) as opened:
                image=ImageOps.exif_transpose(opened).convert('RGB');image.thumbnail((1280,1280),Image.Resampling.LANCZOS);out=temp/f'image_{index:02}.jpg';image.save(out,quality=94);prepared.append(out)
        measured=extract_palette(images);defaults=json.loads((root/'style/visual.json').read_text(encoding='utf-8'));vocab=load_vocab(root)
        if config.llm.provider=='fake':
            from guideforge.fixtures import style_extract
            extracted=style_extract(defaults,vocab);extracted['image_style']={'look':'Match the measured reference palette, lighting, composition and texture.','avoid':'Do not copy characters, logos, brand names or readable text.'}
        else:
            data=ensure_data(config,root);db=connect(data/'guideforge.db');migrate(db);logger=setup_logging(data)
            try:
                call_cfg=config.model_copy(deep=True);call_cfg.llm.max_images=max(len(prepared),call_cfg.llm.max_images);call_cfg.llm.image_max_side=1280
                provider=get_provider('llm',call_cfg.llm.provider,config=call_cfg,root=root,quota=Quota(db,call_cfg));style,_=load_style(root/'style');ctx=JobContext('stylefrom-images',temp,call_cfg,style,{'llm':provider},db,logger,root=root)
                schema=load_schema('style_extract');schema['properties']['image_style']={'type':'object','properties':{'look':{'type':'string'},'avoid':{'type':'string'}},'required':['look','avoid'],'additionalProperties':False};schema['required'].append('image_style')
                prompt=render_prompt('style_extract',ctx,measurements_json=json.dumps({'palette':measured}),vocab_json=json.dumps(vocab))+'\nReturn image_style look and avoid text that describes the measured appearance, not the source content.'
                original=ctx.complete
                ctx.complete=lambda task,prompt,**kwargs:original(task,prompt,images=prepared,**kwargs)
                extracted=draft_with_repair(ctx,'style_extract',prompt,schema,lambda value:[e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(value)])
            finally:
                db.close()
                for handler in logger.handlers[:]:logger.removeHandler(handler);handler.close()
        # Save to a temporary profile tree, so --overwrite never deletes unrelated profile files.
        profile_root=temp/'profile_root';(profile_root/'style').mkdir(parents=True);shutil.copyfile(root/'style/visual.json',profile_root/'style/visual.json');(profile_root/'config').mkdir();shutil.copyfile(root/'config/motion_vocab.json',profile_root/'config/motion_vocab.json')
        generated=save_profile(extracted,{'palette':measured,'inputs':len(prepared)},root=profile_root,name=name)
        visual=json.loads((generated/'visual.json').read_text(encoding='utf-8'));visual['colors']=palette_colors(measured,defaults['colors']);visual['image_style']=extracted.get('image_style',defaults.get('image_style',{}));atomic_text(generated/'visual.json',json.dumps(visual,indent=2)+'\n')
        from guideforge.style_profiles import topic
        atomic_text(generated/'topic.json',json.dumps(topic(root,'default'),indent=2)+'\n')
        for filename in ('pronunciation.json','feedback_rules.md'):
            if (root/'style'/filename).exists():shutil.copyfile(root/'style'/filename,generated/filename)
        refs=generated/'refs';refs.mkdir();indices=sorted({round(i*(len(prepared)-1)/max(1,min(4,len(prepared))-1)) for i in range(min(4,len(prepared)))}) if len(prepared)>1 else [0]
        for index,source_index in enumerate(indices,1):shutil.copyfile(prepared[source_index],refs/f'{index:02}.jpg')
        write_swatch(measured,generated/'palette.png');atomic_text(generated/'style_report.md',(generated/'STYLEFROM_REPORT.md').read_text(encoding='utf-8')+'\nPalette measured in code: '+', '.join(measured)+'\nNo LLM colour choices were used.\n')
        target.mkdir(parents=True,exist_ok=True)
        for source in generated.iterdir():
            if source.is_dir():
                destination=target/source.name;destination.mkdir(exist_ok=True)
                if overwrite:
                    for stale in destination.glob('*'):
                        if stale.is_file():stale.unlink()
                for child in source.iterdir():shutil.copyfile(child,destination/child.name)
            else:shutil.copyfile(source,target/source.name)
    return {'profile':name,'path':str(target),'report':str(target/'style_report.md'),'palette':measured,'swatch':str(target/'palette.png'),'changed':True,'references':len(indices)}
