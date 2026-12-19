"""Focused identity research and spoken-location checks without external calls."""
import json
import logging
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from PIL import Image
from guideforge.car_evidence import refine_car_evidence,narration_settings
from guideforge.car_guide import narration_problems
from guideforge.core.hashing import load_style
from guideforge.paths import repo_root
from guideforge.providers.base import LLMResult


def test_unknown_identity_is_researched_again_with_individual_frames_and_map_bounds(tmp_path: Path,monkeypatch: Any) -> None:
    style,_=load_style(repo_root()/'style','car-guide');settings=style['visual.json']['guide']
    transcript=tmp_path/'transcript.txt';transcript.write_text('',encoding='utf-8')
    def extract(source: Path,seconds: float,path: Path) -> None:
        path.parent.mkdir(parents=True,exist_ok=True);Image.new('RGB',(48,80),'blue').save(path)
    monkeypatch.setattr('guideforge.car_evidence.extract_frame',extract)
    data={'topic':'Vehicle guide','game_context':'GTA','key_moments':[{'id':'hero','kind':'gameplay','time_s':2,'description':'Car front and side','vehicle_visibility':'full_three_quarter'},{'id':'map1','kind':'map','time_s':5,'zoom_rank':1,'description':'Map and area label','source_bounds':[0,0,1,1]}]}
    good={'vehicle_identity':{'name':'Example Make Model','kind':'inspiration','evidence':'visual_research','evidence_text':'Matching body and headlights','real_life_name':'Example Make Model','gta_name':'Example GTA Vehicle','game_name':'GTA Online','confidence':'medium','source_urls':['https://example.test/vehicle-reference']},'map_location':{'area_name':'Harbor District','evidence_text':'Visible source map label','landmarks':['garage by the water'],'reference_moment_ids':['map1'],'navigable':True,'source_bounds':[.1,.2,.9,.8]}}
    good.update(subject_scope='single_vehicle',instruction_reading='One vehicle is the focus.',
                vehicle_identities=[{**good['vehicle_identity'],'moment_ids':['hero']}])
    bad=deepcopy(good);bad['vehicle_identity'].update(name='',kind='unknown',evidence='none',confidence='low')
    calls=[]
    def complete(task: str,prompt: str,**options: Any) -> LLMResult:
        calls.append((prompt,options));assert task=='vehicle_identity' and options['search'] is True
        assert len(options['images'])==2
        return LLMResult('',bad if len(calls)==1 else good,'fake',{})
    ctx=SimpleNamespace(config=SimpleNamespace(llm=SimpleNamespace(max_images=8)),logger=logging.getLogger('test'),complete=complete,stage_dir=lambda name:tmp_path,previous=lambda name:SimpleNamespace(files={'text':transcript.name}))
    assert refine_car_evidence(ctx,data,tmp_path/'source.mp4',tmp_path,10,settings)==[]
    assert len(calls)==2 and 'Identify the visible car' in calls[1][0]
    assert data['key_moments'][1]['source_bounds']==[.1,.2,.9,.8]
    assert json.loads((tmp_path/'car_evidence.json').read_text(encoding='utf-8'))['vehicle_identity']['name']=='Example Make Model'
    rules=narration_settings(style,data)
    bad_script={'beats':[{'id':'hook','kind':'hook','text':settings['opening_prefix']+' a blue supercar.'},{'id':'step','kind':'tip','text':'Head over to the garage.'}]}
    errors=narration_problems(bad_script,rules)
    assert any('Example Make Model' in e for e in errors)
    assert any('Example GTA Vehicle' in e for e in errors)
    assert any('Harbor District' in e for e in errors)
    assert any('Say the game' in e for e in errors)
    good_script={'beats':[{'id':'hook','kind':'hook','text':settings['opening_prefix']+' an Example Make Model-inspired car in GTA Online.'},{'id':'step','kind':'tip','text':'Head to Harbor District and enter the garage by the water to get the Example GTA Vehicle.'}]}
    assert narration_problems(good_script,rules)==[]
    good_script['beats'][0]['text']=good_script['beats'][0]['text'].replace('GTA Online','Grand Theft Auto Online')
    assert narration_problems(good_script,rules)==[]
    data['map_location']['area_name']='';rules=narration_settings(style,data)
    good_script['beats'][1]['text']='Head to this area and enter the garage by the water to get the Example GTA Vehicle.'
    assert narration_problems(good_script,rules)==[]
