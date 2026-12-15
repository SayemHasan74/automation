"""Inspect individual source frames for car identity and usable map directions."""
import json
from copy import deepcopy
from pathlib import Path
from typing import Any
from guideforge.core.context import JobContext
from guideforge.car_guide import hero_frame
from guideforge.contact_sheets import thin_evenly
from guideforge.media import extract_frame
from guideforge.part4_artifacts import draft_with_repair
from guideforge.platform_utils import atomic_text
from guideforge.prompts import wrap_untrusted
from guideforge.schemas import load_schema


def refine_car_evidence(ctx: JobContext,data: dict,source: Path,folder: Path,duration: float,settings: dict) -> list[str]:
    moments=data['key_moments'];selected=[]
    cars=[m for m in moments if m.get('kind')!='map']
    for _ in range(min(3,len(cars))):
        best=hero_frame(cars,settings)
        selected.append(best);cars=[m for m in cars if m['id']!=best['id']]
    maps=sorted((m for m in moments if m.get('kind')=='map'),key=lambda m:m.get('zoom_rank',0))
    selected+=thin_evenly(maps,settings['map_max_views'])
    selected=selected[:min(settings['evidence_max_frames'],ctx.config.llm.max_images)]
    images=[];index=[];warnings=[]
    from guideforge.errors import ToolError
    for number,moment in enumerate(selected,1):
        path=folder/'identity_map_evidence'/f'source_{number:02}.jpg'
        try:extract_frame(source,min(max(0,moment['time_s']),max(0,duration-.1)),path)
        except ToolError:
            warnings.append('Identity/location inspection skipped unavailable frame '+moment['id']);continue
        images.append(path);index.append({'image':len(images),'id':moment['id'],'description':moment['description'],'kind':moment.get('kind'),'time_s':moment['time_s']})
    original=load_schema('understand')['properties']
    schema={'type':'object','properties':{key:deepcopy(original[key]) for key in ('vehicle_identity','map_location')},'required':['vehicle_identity','map_location'],'additionalProperties':False}
    transcript=(ctx.stage_dir('transcribe')/ctx.previous('transcribe').files['text']).read_text(encoding='utf-8')
    prompt=settings['identity_instructions']+'\n'+wrap_untrusted('source evidence',json.dumps({'topic':data['topic'],'game_context':data['game_context'],'transcript':transcript,'previous_identity':data.get('vehicle_identity',{}),'frames':index},ensure_ascii=False))
    def validate(value: dict) -> list[str]:
        import jsonschema
        errors=list(jsonschema.Draft202012Validator(schema).iter_errors(value))
        if errors:return [e.message for e in errors]
        identity=value['vehicle_identity'];problems=[]
        if not identity['name'].strip() or identity['kind']=='unknown' or identity['evidence']=='none' or identity['confidence']=='low':
            problems.append('Identify the visible car before writing the guide: inspect its shape, lights, grille, vents and source labels; research the real-life inspiration or exact GTA vehicle. Use a supported manufacturer/inspiration when an exact real-life model is uncertain, or the GTA name. Do not return a generic colored supercar or invent a match.')
        ids={m['id'] for m in moments if m.get('kind')=='map'}
        if any(name not in ids for name in value['map_location']['reference_moment_ids']):problems.append('Map reference IDs must be actual source map frames.')
        bounds=value['map_location']['source_bounds']
        if not 0<=bounds[0]<bounds[2]<=1 or not 0<=bounds[1]<bounds[3]<=1:problems.append('Map source_bounds must enclose the complete useful map viewport, with increasing left/right and top/bottom coordinates.')
        return problems
    value=draft_with_repair(ctx,'vehicle_identity',prompt,schema,validate,repair_attempts=settings['identity_repair_attempts'],images=images,search=True)
    data.update(value)
    if maps:
        for moment in moments:
            if moment.get('kind')=='map':moment['source_bounds']=value['map_location']['source_bounds']
        zoom_path=folder/'map_zoom.json'
        if zoom_path.is_file():
            zoom=json.loads(zoom_path.read_text(encoding='utf-8'));zoom['source_bounds']=value['map_location']['source_bounds'];atomic_text(zoom_path,json.dumps(zoom,indent=2)+'\n')
    atomic_text(folder/'car_evidence.json',json.dumps(value,indent=2,ensure_ascii=False)+'\n')
    if not value['map_location']['navigable']:warnings.append('Map readability needs human review; use the best actual source views and visible approach landmarks.')
    return warnings


def narration_settings(style: dict,understanding: dict) -> dict:
    from guideforge.car_guide import policy
    guide=policy(style)
    if not guide:return {}
    identity=understanding.get('vehicle_identity',{})
    valid=identity.get('evidence') in {'spoken','on_screen','mixed','visual_research'}
    name=(identity.get('real_life_name') or identity.get('gta_name') or identity.get('name','')) if valid else ''
    location=understanding.get('map_location',{})
    return {**guide,'source_vehicle_name':name,'source_gta_name':identity.get('gta_name',''),'source_game_name':(identity.get('game_name') or guide.get('game_name_fallback','GTA')) if identity else '','source_area_name':location.get('area_name',''),'source_area_fallback':guide.get('unnamed_area_phrase','this area') if location and not location.get('area_name') else ''}
