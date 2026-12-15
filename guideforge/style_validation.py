"""Schemas for editable style JSON, inferred from shipped fields plus explicit limits."""
import json
from pathlib import Path
from typing import Any
import jsonschema
from guideforge.server.security import ServiceError


def shape(value: Any) -> dict:
    if isinstance(value,bool):return {'type':'boolean'}
    if isinstance(value,(int,float)):return {'type':'number'}
    if isinstance(value,str):return {'type':'string'}
    if isinstance(value,list):return {'type':'array','items':shape(value[0]) if value else {'type':'string'}}
    if isinstance(value,dict):return {'type':'object','properties':{key:shape(item) for key,item in value.items()},'additionalProperties':False}
    return {}


def validate(root: Path,file: str,value: dict) -> None:
    from guideforge.style_profiles import default_topic
    if file=='topic.json':schema=shape(default_topic())
    elif file=='pronunciation.json':schema={'type':'object','additionalProperties':{'type':'string'}}
    elif file=='voice.json':
        schema={'type':'object','properties':{key:{'type':'string'} for key in ('voice','rate','pitch','volume')},'additionalProperties':False}
        schema['properties']['rate']['pattern']=r'^(?:[+-]\d{1,3}%)?$';schema['properties']['pitch']['pattern']=r'^(?:[+-]\d{1,3}Hz)?$';schema['properties']['volume']['pattern']=r'^(?:[+-]\d{1,3}%)?$'
    else:
        sample=json.loads((root/'style/visual.json').read_text(encoding='utf-8'));schema=shape(sample);schema['properties']['image_avoid']={'type':'array','items':{'type':'string'}};schema['properties']['image_style']={'type':'object','properties':{'look':{'type':'string'},'avoid':{'type':'string'}},'additionalProperties':False}
        if 'guide' in schema['properties']:
            controls=schema['properties']['guide']['properties']
            for key in ('map_min_views','map_max_views','review_attempts'):
                controls[key]={'type':'integer','minimum':1,'maximum':12}
            for key in ('frame_top_pct','frame_height_pct','frame_margin_pct','headline_top_pct','headline_height_pct','caption_top_pct','caption_height_pct'):
                controls[key]={'type':'number','minimum':0,'maximum':100}
            controls['map_mode']={'enum':['auto','discrete']}
            controls['map_final_hold_seconds']={'type':'number','exclusiveMinimum':0}
            controls['map_max_speed']={'type':'number','minimum':1}
            controls['map_transition_frames']={'type':'integer','minimum':0}
            controls['map_zoom_scale']={'type':'array','items':{'type':'number','exclusiveMinimum':0,'maximum':1},'minItems':2,'maxItems':2}
            controls['map_hold_seconds']={'type':'number','exclusiveMinimum':0}
            controls['analysis_sample_seconds']={'type':'number','minimum':0.5}
            controls['map_scan_radius_seconds']={'type':'number','exclusiveMinimum':0}
            controls['map_scan_step_seconds']={'type':'number','minimum':0.1}
            controls['map_scan_max_frames']={'type':'integer','minimum':1,'maximum':60}
            if 'presentation' in controls:
                controls['presentation']['properties']['frame_fit']={'enum':['contain','cover']}
                controls['presentation']['properties']['template']={'enum':['basic','stacked_editorial']}
            schema['properties']['guide']['allOf']=[{'if':{'properties':{'enabled':{'const':True}}},'then':{'required':list(controls)}}]
        schema['properties']['background']['properties']['mode']={'enum':['fallback','always']}
        schema['properties']['camera']['properties']['intensity']={'type':'number','minimum':0,'maximum':1}
        schema['properties']['captions']['properties']['max_words_on_screen']={'type':'integer','minimum':1}
        schema['properties']['colors']={'type':'object','properties':{key:{'type':'string','pattern':'^#[0-9a-fA-F]{6}$'} for key in ('primary','accent','shadow')},'additionalProperties':False}
    guide=value.get('guide',{})
    if file=='visual.json' and guide.get('enabled'):
        top=guide.get('frame_top_pct',25);end=top+guide.get('frame_height_pct',50)
        if guide.get('headline_top_pct',12)+guide.get('headline_height_pct',10)>top or end>guide.get('caption_top_pct',82) or guide.get('caption_top_pct',82)+guide.get('caption_height_pct',12)>100:
            raise ServiceError('style_schema','Keep the headline above the game frame and captions below it, inside the canvas.')
    errors=list(jsonschema.Draft202012Validator(schema).iter_errors(value))
    if errors:
        error=errors[0];field='.'.join(map(str,error.absolute_path)) or file;raise ServiceError('style_schema','Check '+field+': '+error.message)
