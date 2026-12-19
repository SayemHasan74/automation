"""Validate and translate final scene/audio/visual artifacts to frame units."""
import json
import hashlib
import math
from pathlib import Path
from typing import Any
import jsonschema
from guideforge.config import merge
from guideforge.core.context import JobContext
from guideforge.errors import ValidationFailure
from guideforge.part4_artifacts import stage_json,read_json
from guideforge.platform_utils import atomic_text
from guideforge.render_assets import motion_defaults,prepare_public
from guideforge.schemas import load_schema


def validate_manifest(manifest: dict[str,Any]) -> None:
    errors=list(jsonschema.Draft202012Validator(load_schema('render_manifest')).iter_errors(manifest))
    problems=[f"{'.'.join(str(p) for p in error.absolute_path) or '$'}: {error.message}" for error in errors]
    if not errors:
        scenes=manifest['scenes']
        if scenes[0]['start_f']!=0:problems.append('scenes.0.start_f: must be 0')
        if scenes[-1]['end_f']!=manifest['duration_frames']:problems.append('scenes: must end at duration_frames')
        for i,scene in enumerate(scenes):
            if scene['end_f']<=scene['start_f']:problems.append(f'scenes.{i}: nonpositive length')
            if i and scenes[i-1]['end_f']!=scene['start_f']:problems.append(f'scenes.{i}.start_f: gap or overlap')
            if scene['start_f']<scene['in_overlap_f']:problems.append(f'scenes.{i}.in_overlap_f: starts before frame 0')
            if scene['transition_in']['frames']!=scene['in_overlap_f']:problems.append(f'scenes.{i}.transition_in.frames: must match in_overlap_f')
            if i and scenes[i-1]['out_overlap_f']!=scene['in_overlap_f']:problems.append(f'scenes.{i}.in_overlap_f: must match previous out_overlap_f')
            if i and scene['in_overlap_f']>cap_overlap(scene['in_overlap_f'],scene['start_f'],scenes[i-1]['end_f']-scenes[i-1]['start_f'],scene['end_f']-scene['start_f']):problems.append(f'scenes.{i}.in_overlap_f: exceeds 40 percent cap')
            for j,word in enumerate(scene['words']):
                if not 0<=word['start_f']<word['end_f']<=manifest['duration_frames']:problems.append(f'scenes.{i}.words.{j}: invalid frame interval')
    if problems:raise ValidationFailure(problems)


def cap_overlap(requested: int,start: int,previous_length: int,length: int) -> int:
    return max(0,min(requested,start,math.floor(previous_length*0.4),math.floor(length*0.4)))


def build_manifest(ctx: JobContext,*,warnings: list[str] | None = None) -> dict[str,Any]:
    warnings=warnings if warnings is not None else []
    plan=stage_json(ctx,'scene_plan','json');visuals=stage_json(ctx,'visuals','json')
    timeline=read_json(ctx.stage_dir('voice')/'timeline.json');words=read_json(ctx.stage_dir('voice')/'words.json')
    visual_style=ctx.style['visual.json'];motion=merge(motion_defaults(),visual_style.get('motion',{}))
    motion['depth_segments']=list(ctx.config.render.depth_segments)
    public=ctx.stage_dir('render')/'public'
    assets,background=prepare_public(visuals,ctx.stage_dir('visuals'),public,ctx.root,motion,visual_style.get('background',{}).get('file') or visual_style.get('background',{}).get('active',''),allow_map_video=visual_style.get('guide',{}).get('map_mode')!='discrete')
    from guideforge.fonts import copy_fonts,resolve_font,missing_glyphs
    from guideforge.text_schedule import schedule_text_items,text_defaults,caption_defaults
    fonts=copy_fonts(visual_style,public,root=ctx.root)
    captions=merge(caption_defaults(),visual_style.get('captions',{}))
    text_settings=merge(text_defaults(),visual_style.get('text3d',{}))
    for role in ('heading','body'):
        content=' '.join(item['text'] for scene in plan['scenes'] for item in scene['text_stack'] if role=='heading')
        if captions.get('font','heading')==role:content+=' '+' '.join(word['word'] for word in words)
        absent=missing_glyphs(resolve_font(role,visual_style,root=ctx.root),content)
        if absent:warnings.append(f"Font {role} missing glyphs: {', '.join(absent)}")
    fps=ctx.config.video.fps;frame=lambda ms:round(ms/1000*fps)
    duration=frame(timeline['duration_ms'])
    starts={s['id']:s for s in timeline['scenes']};pictures={s['scene_id']:s for s in visuals['scenes']}
    order=[s['id'] for s in plan['scenes']]
    if order!=[s['id'] for s in timeline['scenes']] or set(order)!=set(pictures):
        raise ValidationFailure(['scenes: scene_plan, timeline and visuals ids/order must agree'])
    if timeline['scenes'][0]['start_ms']!=0 or timeline['scenes'][-1]['end_ms']!=timeline['duration_ms'] or any(a['end_ms']!=b['start_ms'] for a,b in zip(timeline['scenes'],timeline['scenes'][1:])):
        raise ValidationFailure(['timeline.scenes: scenes must be contiguous over the full narration'])
    scenes=[]
    for i,scene in enumerate(plan['scenes']):
        identifier=scene['id'];timed=starts[identifier];picture=pictures[identifier];files=assets[identifier]
        start=frame(timed['start_ms']);end=frame(timeline['scenes'][i+1]['start_ms']) if i+1<len(order) else duration
        transition='cut' if i==0 else plan['scenes'][i-1]['transition_out']
        requested=int(visual_style.get('transitions',{}).get('duration_frames',12)) if transition!='cut' else 0
        overlap=cap_overlap(requested,start,scenes[-1]['end_f']-scenes[-1]['start_f'],end-start) if i else 0
        if overlap<requested:
            warnings.append(f"Scene {identifier}: transition overlap capped {requested} -> {overlap} frames")
        if i:scenes[-1]['out_overlap_f']=overlap
        scene_words=[{**word,'start_f':frame(word['start_ms']),'end_f':max(frame(word['start_ms'])+1,frame(word['end_ms']))} for word in words if word['scene_id']==identifier]
        scenes.append({'id':identifier,'start_f':start,'end_f':end,'in_overlap_f':overlap,'out_overlap_f':0,'kind':{'as_is':'generated','reference':'generated','source_map':'generated'}.get(picture['kind'],picture['kind']),'layout':scene['layout'],'depth_hint':scene['visual']['depth_hint'],**{key:files[key] for key in ('image','depth','fg','bg','shadow','background_video')},'camera':{**scene['camera'],'subject_center':files['subject_center']},'transition_in':{'type':transition,'frames':overlap},'text_stack':scene['text_stack'],'words':scene_words,'beat_ids':scene['beat_ids']})
    for scene in scenes:
        if assets[scene['id']].get('map_images'):scene['map_images']=assets[scene['id']]['map_images']
        if assets[scene['id']].get('map_video'):scene['map_video']=assets[scene['id']]['map_video']
        if pictures[scene['id']].get('image_fit'):scene['image_fit']=pictures[scene['id']]['image_fit']
        card=next((s.get('guide_card') for s in plan['scenes'] if s['id']==scene['id']),None)
        if card:scene['guide_card']=card
    format_name=ctx.config.video.formats[0];dimensions=getattr(ctx.config.video,format_name)
    manifest={'job_id':ctx.job_id,'fps':fps,'width':dimensions.width,'height':dimensions.height,'duration_frames':duration,'format':format_name,'style':{key:visual_style.get(key,{}) for key in ('colors','fonts','captions','text3d','camera','transitions')},'scenes':scenes}
    manifest['fonts']=fonts
    manifest['words']=[{key:word[key] for key in ('word','beat_id','scene_id','emphasis')}|{'start_f':frame(word['start_ms']),'end_f':max(frame(word['start_ms'])+1,frame(word['end_ms']))} for word in words]
    manifest['style']['fonts']=fonts
    manifest['style']['captions']=captions
    manifest['style']['text3d']=text_settings
    for scene in scenes:
        scene['text_stack']=schedule_text_items(scene,manifest['words'],fps,text_settings['enter_frames'],text_settings['exit_frames'])
    manifest['style']['motion']=motion
    from guideforge.car_guide import policy
    guide=policy(ctx.style)
    if guide:
        guide=dict(guide)
        guide['game_label']=stage_json(ctx,'understand','json').get('game_context','GTA')
        manifest['style']['guide']=guide
        for scene in scenes:
            if scene.get('map_images') and (scene['end_f']-scene['start_f'])/fps<len(scene['map_images'])*guide['map_hold_seconds']:
                warnings.append('Map views have less hold time than the profile requests; inspect this sequence during review.')
    if background:manifest['style']['background']={'active':background}
    manifest['render_scale']=ctx.render_scale
    public=ctx.stage_dir('render')/'public'
    manifest['asset_hash']=hashlib.sha256(json.dumps({p.relative_to(public).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(public.rglob('*')) if p.is_file()},sort_keys=True).encode('utf-8')).hexdigest()
    validate_manifest(manifest)
    atomic_text(ctx.stage_dir('render')/'render_manifest.json',json.dumps(manifest,indent=2,ensure_ascii=False))
    for warning in warnings:ctx.logger.warning(warning)
    return manifest
