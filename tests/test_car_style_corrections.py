"""Focused future-style checks: direct narration, full-car hero and closest map."""
import json
from copy import deepcopy
from pathlib import Path
from PIL import Image
from guideforge.car_guide import narration_problems,hero_frame,map_frames
from guideforge.core.hashing import load_style
from guideforge.paths import repo_root
from guideforge.config import load_config
from guideforge.script_checks import check_script,validation_config
from guideforge.part4_fake import fake_script,fake_claims
from guideforge.stages.s03_understand import understanding_schema


def settings() -> dict:
    return load_style(repo_root()/'style','car-guide')[0]['visual.json']['guide']


def test_commentary_rejection_calls_codex_again_with_evidence(caplog) -> None:
    import logging
    from types import SimpleNamespace
    from guideforge.part4_artifacts import draft_with_repair
    from guideforge.providers.base import LLMResult
    policy=settings()
    bad={'beats':[{'id':'tip','kind':'tip','text':'The footage shows the player opening the door.'}]}
    good={'beats':[{'id':'tip','kind':'tip','text':'Open the door and get into the car.'}]}
    calls=[]
    images=[Path('source-frame.png')]
    schema={'type':'object'}
    def complete(task: str,prompt: str,**options: object) -> LLMResult:
        calls.append((task,prompt,options))
        return LLMResult('',bad if len(calls)==1 else good,'fake',{})
    with caplog.at_level(logging.INFO):
        result=draft_with_repair(SimpleNamespace(complete=complete),'script','Source evidence and car recipe',schema,lambda value:narration_problems(value,policy),repair_attempts=3,images=images)
    assert result==good and len(calls)==2
    assert 'narrates another video' in calls[1][1]
    assert 'direct instructions to the viewer' in calls[1][1]
    assert all(options['images']==images and options['schema']==schema for _,_,options in calls)
    assert 'calling Codex for rewrite 1/3' in caplog.text


def test_commentary_is_rejected_and_presenter_guidance_is_allowed() -> None:
    policy=settings()
    bad={'beats':[{'id':'tip','kind':'tip','text':'The footage then shows the player driving through the port.'}]}
    assert narration_problems(bad,policy)
    good={'beats':[{'id':'hook','kind':'hook','text':"Today I'm gonna show you how to find a supercar."},{'id':'tip','kind':'tip','text':'Head to the marked port yard and open the yellow container.'}]}
    assert narration_problems(good,policy)==[]
    cfg=load_config(repo_root());cfg.style.active='car-guide';draft=fake_script()
    draft['beats'][1]['text']='The player opens a door and the footage then shows the car.'
    assert any('narrates another video' in message for message in check_script(draft,fake_claims(),'','',validation_config(cfg,True),narration_policy=policy))
    draft=fake_script();draft['beats'][0]['text']='Hey everyone, find this car by following the marked route.';draft['beats'][0]['emphasis_words']=[]
    assert not any('opener' in message.lower() for message in check_script(draft,fake_claims(),'','',validation_config(cfg,True),narration_policy=policy))


def test_full_car_is_preferred_and_closest_map_is_retained(tmp_path: Path) -> None:
    policy=settings()
    frames=[{'id':'rear','kind':'gameplay','time_s':1,'shot_role':'vehicle_hero','vehicle_visibility':'rear_only','quality_score':5},{'id':'side','kind':'gameplay','time_s':20,'shot_role':'vehicle_hero','vehicle_visibility':'full_side','quality_score':4}]
    assert hero_frame(frames,policy)['id']=='side'
    maps=[]
    for rank in range(5):
        path=tmp_path/f'map{rank}.png';Image.new('RGB',(10,10),(rank*40,30,70)).save(path)
        maps.append({'id':str(rank),'kind':'map','time_s':rank,'zoom_rank':rank,'quality_score':4,'map_marker_visible':True,'file':path.name})
    selected=map_frames(maps,tmp_path,{**policy,'map_max_views':3})
    assert selected[0]['zoom_rank']==0 and selected[-1]['zoom_rank']==4
    assert map_frames(maps,tmp_path,{**policy,'map_max_views':1})[0]['zoom_rank']==4
    for car in (False,True):
        moment=understanding_schema(car)['properties']['key_moments']['items']
        assert set(moment['required'])==set(moment['properties'])


def test_location_views_survive_extraction_and_missing_coverage_is_repaired() -> None:
    from types import SimpleNamespace
    from guideforge.car_guide import source_moments,enforce_plan,location_frames
    from guideforge.part4_artifacts import draft_with_repair
    from guideforge.providers.base import LLMResult
    from guideforge.errors import ValidationFailure
    policy=settings()
    frames=[{'id':'hero','time_s':0,'kind':'gameplay','shot_role':'vehicle_hero','vehicle_visibility':'full_side','importance':5,'needs_screenshot':True}]
    frames += [{'id':f'location{i}','time_s':i+1,'kind':'gameplay','shot_role':'interaction' if i==2 else 'location','importance':1,'needs_screenshot':True} for i in range(3)]
    frames += [{'id':f'car{i}','time_s':i+10,'kind':'gameplay','shot_role':'vehicle_hero','vehicle_visibility':'rear_only','importance':5,'needs_screenshot':True} for i in range(10)]
    selected=source_moments({'key_moments':frames},5,policy)
    required={f['id'] for f in location_frames(frames,policy)}
    assert required <= {f['id'] for f in selected}
    def plan(ids: list[str]) -> dict:
        return {'scenes':[{'id':str(i),'visual':{'key_frame_id':identity},'camera':{},'text_stack':[]} for i,identity in enumerate(ids)]}
    bad=plan(['hero','location0','location0','hero'])
    good=plan(['hero','location0','location1','location2'])
    calls=[]
    def complete(task: str,prompt: str,**options: object) -> LLMResult:
        calls.append(prompt)
        return LLMResult('',bad if len(calls)==1 else good,'fake',{})
    def validate(value: dict) -> list[str]:
        try:enforce_plan(value,selected,policy)
        except ValidationFailure as exc:return [str(exc)]
        return []
    result=draft_with_repair(SimpleNamespace(complete=complete),'scene_plan','Use source-specific approach views',{},validate,repair_attempts=3)
    assert result==good and len(calls)==2
    assert 'One place image is insufficient' in calls[1]


def test_map_views_adapt_to_source_count_and_short_narration() -> None:
    from guideforge.car_guide import map_views_for_duration,enforce_plan,review_image
    from types import SimpleNamespace
    from guideforge.providers.base import LLMResult
    policy=settings()
    maps=[{'id':f'map{i}','kind':'map','zoom_rank':i,'time_s':i,'quality_score':5,'map_marker_visible':True} for i in range(5)]
    assert map_views_for_duration([],2,policy)==[]
    for count in (1,2,3,5):
        selected=map_views_for_duration(maps[:count],2,policy)
        assert len(selected)==1 and selected[0]['id']==f'map{count-1}'
        assert len(map_views_for_duration(maps[:count],20,policy))==min(count,3)
        plan={'scenes':[{'id':'map','visual':{'key_frame_id':maps[0]['id']},'camera':{},'text_stack':[]}]}
        assert enforce_plan(plan,maps[:count],policy)['scenes']
    def complete(task: str,prompt: str,**options: object) -> LLMResult:
        assert 'outfit_changed' in options['schema']['required']
        assert 'outfit is unchanged' in prompt
        return LLMResult('',{'faithful':True,'visibly_redrawn':True,'hero_shot_ok':True,'outfit_changed':False,'hairstyle_changed':False,'issues':['Outfit is unchanged']},'fake',{})
    verdict=review_image(SimpleNamespace(config=SimpleNamespace(llm=SimpleNamespace(provider='codex_cli')),complete=complete),Path('source.png'),Path('new.png'),policy)
    assert verdict['outfit_changed'] is False


def test_missing_name_and_spoken_caveats_trigger_a_corrected_codex_call() -> None:
    from types import SimpleNamespace
    from guideforge.part4_artifacts import draft_with_repair
    from guideforge.providers.base import LLMResult
    policy={**settings(),'source_vehicle_name':'McLaren'}
    bad={'beats':[{'id':'hook','kind':'hook','text':"Today I'll show you how to find this car."},{'id':'step','kind':'tip','text':'Open the container. Availability may differ, and the location has not been independently confirmed.'}]}
    good={'beats':[{'id':'hook','kind':'hook','text':"Today I'm gonna show you how to find a McLaren-inspired supercar."},{'id':'step','kind':'tip','text':'Head to the marked yard and open the yellow container.'}]}
    errors=narration_problems(bad,policy)
    assert any('must name' in e for e in errors)
    assert any('verification caveat' in e for e in errors)
    calls=[]
    def complete(task: str,prompt: str,**options: object) -> LLMResult:
        calls.append(prompt)
        return LLMResult('',bad if len(calls)==1 else good,'fake',{})
    result=draft_with_repair(SimpleNamespace(complete=complete),'script','Use the source vehicle identity',{},lambda value:narration_problems(value,policy),repair_attempts=3)
    assert result==good and len(calls)==2
    assert 'McLaren' in calls[1] and 'verification caveat' in calls[1]
    schema=understanding_schema(True)
    assert 'vehicle_identity' in schema['required']
    identity=schema['properties']['vehicle_identity']
    assert set(identity['properties'])==set(identity['required'])
    assert 'vehicle_identity' not in understanding_schema(False)['properties']


def test_exact_car_opening_and_source_name_share_a_valid_hook() -> None:
    from guideforge.part4_fake import fake_claims,fake_script
    cfg=load_config(repo_root());cfg.style.active='car-guide'
    rules={**settings(),'source_vehicle_name':'McLaren'}
    draft=fake_script();draft['beats'][0]['text']=rules['opening_prefix']+', a McLaren-inspired supercar.';draft['beats'][0]['emphasis_words']=[]
    errors=check_script(draft,fake_claims(),'','',validation_config(cfg,True),narration_policy=rules)
    assert not any('Hook has' in e or 'opening must' in e for e in errors)
    draft['beats'][0]['text']="I'll help you find this McLaren-inspired car."
    assert any('start exactly' in e for e in narration_problems(draft,rules))
