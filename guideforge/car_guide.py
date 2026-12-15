"""Profile-controlled source fidelity for vehicle guides."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any
from PIL import Image
from guideforge.errors import ImageError,ValidationFailure,ToolError
from guideforge.platform_utils import atomic_text
from guideforge.visual_utils import dhash,hamming


def policy(style: dict[str,Any]) -> dict[str,Any]:
    value=style.get('visual.json',{}).get('guide',{})
    return value if value.get('enabled') else {}


def crop_source(path: Path,bounds: list[float]) -> None:
    if len(bounds)!=4 or not 0<=bounds[0]<bounds[2]<=1 or not 0<=bounds[1]<bounds[3]<=1:
        raise ImageError('Source game-frame bounds are invalid. Re-analyze the source video.')
    with Image.open(path) as opened:
        w,h=opened.size
        box=(round(bounds[0]*w),round(bounds[1]*h),round(bounds[2]*w),round(bounds[3]*h))
        if box[2]<=box[0] or box[3]<=box[1]:raise ImageError('Source game frame is empty.')
        image=opened.crop(box);image.save(path)


def map_frames(frames: list[dict],folder: Path,settings: dict) -> list[dict]:
    # Keep the best view at each actual scale; always retain the closest endpoint.
    by_rank: dict[int,list[dict]]={}
    for row in frames:
        if row.get('kind')=='map':by_rank.setdefault(row.get('zoom_rank',0),[]).append(row)
    result=[]
    for rank in sorted(by_rank):
        best=max(by_rank[rank],key=lambda f:(f.get('navigation_selected',False),f.get('map_marker_visible',False),f.get('quality_score',0),f['time_s']))
        if (folder/best['file']).is_file():result.append(best)
    unique=[];hashes=[]
    for row in result:
        with Image.open(folder/row['file']) as opened:fingerprint=hashlib.sha256(opened.convert('RGB').tobytes()).hexdigest()
        if fingerprint in hashes:
            index=hashes.index(fingerprint);unique.pop(index);hashes.pop(index)
        unique.append(row);hashes.append(fingerprint)
    from guideforge.contact_sheets import thin_evenly
    return unique[-1:] if settings['map_max_views']==1 else thin_evenly(unique,settings['map_max_views'])


def enforce_plan(plan: dict,frames: list[dict],settings: dict) -> dict:
    """Keep the director's matching IDs; reject missing evidence rather than invent it."""
    result=deepcopy(plan);known={f['id']:f for f in frames};maps={f['id'] for f in frames if f.get('kind')=='map'}
    if not known:raise ValidationFailure(['Car guides need extracted source frames. Add a source video and analyze it again.'])
    hero=hero_frame(frames,settings)
    if hero and settings.get('prefer_full_car_hero'):result['scenes'][0]['visual']['key_frame_id']=hero['id']
    for scene in result['scenes']:
        visual=scene['visual'];identity=visual.get('key_frame_id')
        if identity not in known:raise ValidationFailure(['Scene '+scene['id']+' must reference a matching real source frame; random generated scenes are disabled.'])
        visual.update(source='key_frame_restyle',reference_strength='medium',depth_hint='ui_panel' if identity in maps else 'flat')
        scene['layout']='split';scene['camera'].update(move='static',intensity=0)
        scene['transition_out']='cut'
        scene['text_stack']=scene['text_stack'][:settings.get('headline_max_lines',1)]
        for index,item in enumerate(scene['text_stack']):item.update(depth_layer=index,enter='fade',exit='fade')
    if maps and not any(s['visual']['key_frame_id'] in maps for s in result['scenes']):
        raise ValidationFailure(['Include a dedicated map scene using one of the actual map reference IDs.'])
    locations={f['id'] for f in location_frames(frames,settings)}
    shown={s['visual']['key_frame_id'] for s in result['scenes'][1:]}
    if locations-shown:
        raise ValidationFailure(['Show the distinct source location/approach/interaction views '+', '.join(sorted(locations))+' in separate matching scenes around the map. One place image is insufficient. Use the existing narration beats separately rather than grouping them all into one scene.'])
    return result


def map_views_for_duration(frames: list[dict],seconds: float,settings: dict) -> list[dict]:
    """Fit real evidence to narration instead of rejecting a short map scene."""
    if not frames:return []
    hold=settings['map_hold_seconds'];final=settings.get('map_final_hold_seconds',hold)
    capacity=max(1,1+int(max(0,seconds-final)//hold))
    maximum=min(settings['map_max_views'],capacity)
    if maximum==1:
        return [max(frames,key=lambda f:(f.get('map_marker_visible',False),f.get('quality_score',0),f.get('zoom_rank',0)))]
    from guideforge.contact_sheets import thin_evenly
    return thin_evenly(frames,maximum)


def review_image(ctx: Any,source: Path,generated: Path,settings: dict) -> dict:
    schema={'type':'object','properties':{'faithful':{'type':'boolean'},'visibly_redrawn':{'type':'boolean'},'hero_shot_ok':{'type':'boolean'},'outfit_changed':{'type':'boolean'},'hairstyle_changed':{'type':'boolean'},'issues':{'type':'array','items':{'type':'string'}}},'required':['faithful','visibly_redrawn','hero_shot_ok','outfit_changed','hairstyle_changed','issues'],'additionalProperties':False}
    if ctx.config.llm.provider=='fake':return {'faithful':True,'visibly_redrawn':True,'hero_shot_ok':True,'outfit_changed':True,'hairstyle_changed':True,'issues':[],'fake':True}
    value=ctx.complete('visual_review',settings['review_instructions']+'\nShot purpose: '+('HERO: show the whole car attractively.' if settings.get('hero_shot') else 'An actual guide interaction/location frame.'),schema=schema,images=[source,generated]).json
    if not isinstance(value,dict) or any(type(value.get(key)) is not bool for key in ('faithful','visibly_redrawn','hero_shot_ok','outfit_changed','hairstyle_changed')) or not isinstance(value.get('issues'),list):
        raise ImageError('Visual comparison did not return a valid result. The scene was not accepted.')
    return value


def record_review(folder: Path,source: Path,verdict: dict) -> None:
    atomic_text(folder/'fidelity.json',json.dumps({'reference_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),**verdict},indent=2)+'\n')


def refine_maps(ctx: Any,data: dict,source: Path,folder: Path,duration: float,settings: dict) -> list[str]:
    """Inspect short neighborhoods around observed maps to recover intermediate zooms."""
    maps=[row for row in data['key_moments'] if row.get('kind')=='map']
    if not maps:return []
    from guideforge.contact_sheets import build_sheets,thin_evenly
    from guideforge.media import extract_frame
    step=settings['map_scan_step_seconds'];radius=settings['map_scan_radius_seconds']
    times=sorted({round(min(max(0,duration-.1),max(0,row['time_s']-radius+i*step)),3) for row in maps for i in range(round(2*radius/step)+1)})
    cols=ctx.config.understand.sheet_cols;rows=ctx.config.understand.sheet_rows
    times=thin_evenly(times,min(settings['map_scan_max_frames'],ctx.config.llm.max_images*cols*rows))
    samples=[];scan_warnings=[]
    for index,timestamp in enumerate(times):
        path=folder/'map_scan'/f'map_sample_{index+1:03}.jpg';path.parent.mkdir(parents=True,exist_ok=True)
        try:extract_frame(source,timestamp,path)
        except ToolError:
            path.unlink(missing_ok=True)
            scan_warnings.append(f'Optional map sample at {timestamp:.2f}s could not be extracted; using other available source views.')
            continue
        samples.append((timestamp,path))
    if not samples:return ['Detailed map sampling was unavailable; retaining the original observed map screenshots.']
    times=[timestamp for timestamp,_ in samples]
    sheets=build_sheets(samples,folder/'map_scan/sheets',cols,rows,ctx.config.llm.image_max_side)
    from guideforge.schemas import load_schema
    item=deepcopy(load_schema('understand')['properties']['key_moments']['items'])
    item['properties']['kind']={'type':'string','const':'map'}
    item['properties']['time_s']={'type':'number','enum':times}
    item['required']=list(item['properties'])
    item['properties']['shot_role']={'type':'string','const':'map'}
    item['properties']['vehicle_visibility']={'type':'string','const':'none'}
    zoom={'type':'object','properties':{'has_zoom':{'type':'boolean'},'start_s':{'type':'number','enum':times},'end_s':{'type':'number','enum':times},'source_bounds':deepcopy(item['properties']['source_bounds'])},'required':['has_zoom','start_s','end_s','source_bounds'],'additionalProperties':False}
    schema={'type':'object','properties':{'views':{'type':'array','items':item,'maxItems':settings['map_max_views']},'zoom':zoom},'required':['views','zoom'],'additionalProperties':False}
    prompt=settings['map_scan_instructions']+'\nAvailable timestamps: '+json.dumps(times)
    value=ctx.complete('map_scan',prompt,schema=schema,images=sheets).json
    import jsonschema
    jsonschema.validate(value,schema)
    selected=value['views']
    if selected and value['zoom']['has_zoom']:
        value['zoom']['start_s']=min(value['zoom']['start_s'],min(row['time_s'] for row in selected))
        value['zoom']['end_s']=max(value['zoom']['end_s'],max(row['time_s'] for row in selected))
    atomic_text(folder/'map_zoom.json',json.dumps(value['zoom'],indent=2)+'\n')
    for index,row in enumerate(selected):
        row.update(id=f'source_map_{index+1}',kind='map',importance=5,needs_screenshot=True)
    if selected:
        data['key_moments']=[m for m in data['key_moments'] if m.get('kind')!='map']+selected
        return scan_warnings
    return [*scan_warnings,'The detailed map scan found no usable map views. Original observed map moments were retained; inspect map coverage during review.']


def card_schema() -> dict[str,Any]:
    return {'type':'object','properties':{'tag':{'type':'string'},'headline_lines':{'type':'array','items':{'type':'string'},'minItems':1,'maxItems':3},'stamp':{'type':'string'}},'required':['tag','headline_lines','stamp'],'additionalProperties':False}


def add_guide_cards(ctx: Any,plan: dict,script: dict,settings: dict) -> list[str]:
    """One content pass supplies editable scene labels, never hard-coded car names."""
    cards=[]
    if ctx.config.llm.provider!='fake':
        item={'type':'object','properties':{'scene_id':{'type':'string'},**card_schema()['properties']},'required':['scene_id',*card_schema()['required']],'additionalProperties':False}
        schema={'type':'object','properties':{'cards':{'type':'array','items':item}},'required':['cards'],'additionalProperties':False}
        prompt=settings['card_instructions']+'\n'+json.dumps({'script':script['beats'],'scenes':[{'id':s['id'],'beat_ids':s['beat_ids']} for s in plan['scenes']]},ensure_ascii=False)
        from guideforge.part4_artifacts import draft_with_repair
        def validate(value: dict) -> list[str]:
            import jsonschema
            errors=list(jsonschema.Draft202012Validator(schema).iter_errors(value))
            if errors:return [error.message for error in errors]
            cards=value['cards']
            if len(cards)!=len(plan['scenes']) or {c['scene_id'] for c in cards}!={s['id'] for s in plan['scenes']}:
                return ['Guide headline cards must cover each scene exactly once.']
            return []
        cards=draft_with_repair(ctx,'guide_cards',prompt,schema,validate)['cards']
    lookup={c['scene_id']:c for c in cards}
    for scene in plan['scenes']:
        card=lookup.get(scene['id'])
        if card:scene['guide_card']={key:card[key] for key in card_schema()['required']}
        else:
            words=' '.join(item['text'] for item in scene['text_stack']).upper().split()
            scene['guide_card']={'tag':settings['presentation']['header_text'],'headline_lines':words[:3] or ['CAR','LOCATION','GUIDE'],'stamp':' '.join(words[:4])}
    return []


def make_map_clip(ctx: Any,scene_id: str,folder: Path,settings: dict) -> tuple[str | None,list[str]]:
    """Use the supplied map zoom without its soundtrack when it fits clearly."""
    metadata=ctx.stage_dir('understand')/'map_zoom.json'
    if settings.get('map_mode')!='auto' or not metadata.is_file():return None,[]
    value=json.loads(metadata.read_text(encoding='utf-8'))
    if not value['has_zoom'] or value['end_s']<=value['start_s']:return None,[]
    timeline=json.loads((ctx.stage_dir('voice')/'timeline.json').read_text(encoding='utf-8'))
    scene=next(row for row in timeline['scenes'] if row['id']==scene_id)
    duration=(scene['end_ms']-scene['start_ms'])/1000
    hold=min(settings['map_final_hold_seconds'],duration*.5)
    source_length=value['end_s']-value['start_s']
    stretch=(duration-hold)/source_length
    if stretch<1/settings['map_max_speed']:
        return None,['The source map zoom would move too quickly in this scene; using the real map views with a final close-up instead.']
    bounds=value['source_bounds'];meta=ctx.previous('ingest').data
    width,height=meta['width'],meta['height']
    left,top=round(bounds[0]*width),round(bounds[1]*height)
    w,h=round((bounds[2]-bounds[0])*width),round((bounds[3]-bounds[1])*height)
    w-=w%2;h-=h%2
    if w<2 or h<2 or left<0 or top<0 or left+w>width or top+h>height:
        raise ImageError('Map viewport bounds are invalid; review the source map scan.')
    from guideforge.media import tool
    from guideforge.subprocess_utils import run_command
    source=ctx.stage_dir('ingest')/ctx.previous('ingest').files['video']
    output=folder/'map_zoom.mp4'
    filters=f'crop={w}:{h}:{left}:{top},setpts={stretch:.8f}*(PTS-STARTPTS),fps={ctx.config.video.fps},tpad=stop_mode=clone:stop_duration={hold:.6f},format=yuv420p'
    run_command([tool('ffmpeg'),'-y','-ss',str(value['start_s']),'-t',str(source_length),'-i',str(source),'-an','-vf',filters,'-t',str(duration),'-c:v','libx264','-preset','fast','-crf','18',str(output)],timeout=ctx.config.render.timeout_sec)
    return output.name,[]


def narration_problems(data: dict,settings: dict) -> list[str]:
    """Reject commentary framing before a generated guide reaches voice-over."""
    import re
    problems=[]
    for beat in data.get('beats',[]):
        text=beat.get('text','')
        if any(re.search(pattern,text,re.IGNORECASE) for pattern in settings.get('narration_forbidden_patterns',[])):
            problems.append('Beat '+str(beat.get('id',''))+' narrates another video/player. Rewrite it as direct viewer instructions; do not mention the video, footage or what the player does.')
        if any(re.search(pattern,text,re.IGNORECASE) for pattern in settings.get('spoken_caveat_patterns',[])):
            problems.append('Beat '+str(beat.get('id',''))+' speaks a verification caveat. Rewrite it as the supported direct guide step; omit claims that cannot be used. Keep verification status in review notes, not the voiceover. Do not claim independent confirmation.')
    name=settings.get('source_vehicle_name','')
    opening=settings.get('opening_prefix','')
    hook=next((beat.get('text','') for beat in data.get('beats',[]) if beat.get('kind')=='hook'),None)
    if opening and hook is not None and not hook.replace('\u2019',"'").startswith(opening):
        problems.append('The opening must start exactly with: '+opening+'. Keep these words unchanged, then add the source-supported car name. Return the complete corrected script.')
    if name and data.get('beats'):
        clean=lambda text:re.sub(r'[^\w]+',' ',text.casefold()).strip()
        if ' '+clean(name)+' ' not in ' '+clean(data['beats'][0].get('text',''))+' ':
            problems.append('The opening must name the source-supported car: '+name+'. Use the named inspiration or in-game name instead of this car. Return a complete corrected script.')
    clean=lambda text:re.sub(r'[^\w]+',' ',text.casefold()).strip()
    spoken=' '+clean(' '.join(beat.get('text','') for beat in data.get('beats',[])))+' '
    gta_name=settings.get('source_gta_name','')
    if gta_name and ' '+clean(gta_name)+' ' not in spoken:
        problems.append('Name the actual GTA vehicle aloud: '+gta_name+'. Keep the supported real-life inspiration in the hook when available; include the GTA name as well.')
    area=settings.get('source_area_name') or settings.get('source_area_fallback','')
    if area and ' '+clean(area)+' ' not in spoken:
        problems.append('Speak the source map area aloud: '+area+'. Use its readable actual area name, or the configured generic area phrase when no name is visible. Add concrete source landmarks, not commentary or a verification caveat.')
    game_spoken=hook is not None and ('gta' in clean(hook).split() or 'grand theft auto' in clean(hook))
    if settings.get('require_game_in_hook') and settings.get('source_game_name') and hook is not None and not game_spoken:
        problems.append('Say the game in the opening: '+settings['source_game_name']+'. Use GTA when the exact GTA version is not established.')
    if settings.get('require_action_steps'):
        action=settings['action_step_pattern']
        if not any(re.search(action,beat.get('text',''),re.IGNORECASE) for beat in data.get('beats',[]) if beat.get('kind')=='tip'):
            problems.append('The guide needs direct action steps telling the viewer where to go and what to do.')
    return problems


def hero_frame(frames: list[dict],settings: dict) -> dict | None:
    candidates=[f for f in frames if f.get('kind')!='map']
    if not candidates:return None
    preference=settings.get('hero_visibility_preference',['full_three_quarter','full_side','partial','rear_only','none'])
    def score(frame: dict) -> tuple:
        visibility=frame.get('vehicle_visibility','none')
        rank=preference.index(visibility) if visibility in preference else len(preference)
        return (rank,frame.get('shot_role')!='vehicle_hero',-frame.get('quality_score',0),frame['time_s'])
    return min(candidates,key=score)


def source_moments(data: dict,limit: int,settings: dict) -> list[dict]:
    candidates=sorted((m for m in data['key_moments'] if m['needs_screenshot']),key=lambda m:(-m['importance'],-m.get('quality_score',0),m['time_s']))
    if not settings:return candidates[:limit]
    hero=hero_frame(candidates,settings)
    maps=sorted((m for m in candidates if m.get('kind')=='map'),key=lambda m:m.get('zoom_rank',0))
    from guideforge.contact_sheets import thin_evenly
    locations=location_frames(candidates,settings)[:max(0,limit-(1 if hero else 0))]
    maps=thin_evenly(maps,min(settings['map_max_views'],max(0,limit-len(locations)-(1 if hero else 0))))
    selected=([hero] if hero else [])+locations+maps
    ids={m['id'] for m in selected}
    selected += [m for m in candidates if m['id'] not in ids][:max(0,limit-len(selected))]
    return selected[:limit]


def location_frames(frames: list[dict],settings: dict) -> list[dict]:
    """Reserve source-specific establishing, entrance and interaction evidence."""
    maximum=settings.get('location_min_views',0)
    candidates=sorted((f for f in frames if f.get('kind')!='map' and f.get('shot_role') in {'location','interaction'}),key=lambda f:f['time_s'])
    selected=[]
    for role in ('location','interaction'):
        choices=[f for f in candidates if f.get('shot_role')==role]
        if choices:selected.append(max(choices,key=lambda f:f.get('quality_score',0)))
    from guideforge.contact_sheets import thin_evenly
    ids={f['id'] for f in selected}
    selected+=thin_evenly([f for f in candidates if f['id'] not in ids],max(0,maximum-len(selected)))
    return sorted(selected[:maximum],key=lambda f:f['time_s'])
