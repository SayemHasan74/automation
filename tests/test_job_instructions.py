"""Subject instructions, source coverage and versioned resume."""
from pathlib import Path
from typing import Any

from guideforge.car_guide import narration_problems, source_moments
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.inputs import add_notes
from guideforge.job_instructions import instruction_block, job_instruction, with_job_instruction


def test_instruction_block_and_empty_note(tmp_path: Path) -> None:
    style={'style_guide.md':'Base style','voice.json':{'voice':'selected'},'refs/example.jpg':'binary'}
    assert with_job_instruction('original',tmp_path,style)=='original'
    (tmp_path/'notes.txt').write_text('Many cars at one location',encoding='utf-8')
    block=instruction_block(tmp_path,style)
    assert 'USER INSTRUCTION (highest priority)' in block
    assert 'Many cars at one location' in block and 'Base style' in block
    assert 'refs/example.jpg' not in block
    assert job_instruction(tmp_path)=='Many cars at one location'


def test_selected_cars_are_retained_and_spoken() -> None:
    def moment(name: str, time: int, visibility: str) -> dict:
        return dict(id=name,time_s=time,description=name,importance=5,needs_screenshot=True,
                    kind='gameplay',vehicle_visibility=visibility,quality_score=5)
    data={'key_moments':[moment('first',1,'full_side'),moment('second',2,'full_side'),
                         moment('unrelated',3,'full_side')],
          'vehicle_identities':[{'real_life_name':'Alpha','moment_ids':['first']},
                                {'real_life_name':'Beta','moment_ids':['second']}]}
    frames=source_moments(data,1,{'hero_visibility_preference':['full_side']})
    assert {f['id'] for f in frames}=={'first','second'}
    settings={'source_vehicles':data['vehicle_identities'],'subject_scope':'multiple_vehicles'}
    assert any('Beta' in problem for problem in narration_problems({'beats':[{'text':'Find Alpha.'}]},settings))
    assert not narration_problems({'beats':[{'text':'Find Alpha and Beta.'}]},settings)


def test_notes_change_versions_only_from_understand(workspace: Any) -> None:
    root,cfg=workspace
    job=create_job('https://www.instagram.com/reel/INSTRUCTIONTEST/',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='understand')
    folder=root/cfg.app.data_dir/'jobs'/job
    add_notes(job,'many supercars in one location, make a how-to-get-them video',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='understand')
    assert (folder/'01_ingest/v1/result.json').is_file()
    assert not (folder/'01_ingest/v2').exists()
    assert (folder/'03_understand/v2/.done').is_file()
    add_notes(job,'Focus on one vehicle only',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='understand')
    assert (folder/'03_understand/v3/.done').is_file()
    run_job(job,config=cfg,root=root,up_to='understand')
    assert not (folder/'03_understand/v4').exists()


def test_all_model_tasks_receive_instruction(workspace: Any, monkeypatch: Any) -> None:
    import logging
    from contextlib import nullcontext
    from guideforge.core.context import JobContext
    from guideforge.providers.base import LLMResult
    root,cfg=workspace
    (root/'notes.txt').write_text('Cover every car',encoding='utf-8')
    calls=[]
    class Provider:
        accounts_quota=True
        def complete(self,task: str,prompt: str,**kwargs: Any) -> LLMResult:
            calls.append((task,prompt))
            return LLMResult('',{},'fixture',{})
    monkeypatch.setattr('guideforge.activity.heartbeat',lambda *a:nullcontext())
    monkeypatch.setattr('guideforge.activity.emit',lambda *a,**kw:None)
    ctx=JobContext('test',root,cfg,{'style_guide.md':'Base style'},{'llm':Provider()},None,logging.getLogger('test'))
    for task in ('understand','map_scan','vehicle_identity','factcheck','script','scene_plan','visual_review','packaging'):
        ctx.complete(task,'Original prompt')
    assert len(calls)==8
    assert all('USER INSTRUCTION (highest priority)' in prompt and 'Cover every car' in prompt
               and 'Base style' in prompt for _,prompt in calls)


def test_scene_coverage_requires_each_available_vehicle() -> None:
    from guideforge.car_guide import vehicle_coverage_problems
    source={'subject_scope':'multiple_vehicles','vehicle_identities':[
        {'name':'Alpha','moment_ids':['a']},{'name':'Beta','moment_ids':['b']}]}
    frames=[{'id':'a'},{'id':'b'}]
    plan={'scenes':[{'visual':{'key_frame_id':'a'}}]}
    assert any('Beta' in p for p in vehicle_coverage_problems(plan,frames,source))
    plan['scenes'].append({'visual':{'key_frame_id':'b'}})
    assert vehicle_coverage_problems(plan,frames,source)==[]


def test_multiple_visible_cars_allow_descriptive_identities(tmp_path: Path, monkeypatch: Any) -> None:
    import logging
    from types import SimpleNamespace
    from guideforge.car_evidence import refine_car_evidence
    from guideforge.providers.base import LLMResult
    from guideforge.core.hashing import load_style
    from guideforge.paths import repo_root
    style,_=load_style(repo_root()/'style','car-guide')
    transcript=tmp_path/'transcript.txt'
    transcript.write_text('',encoding='utf-8')
    def vehicle(name: str, moment: str) -> dict:
        return dict(name=name,kind='unknown',evidence='none',evidence_text='Visible color and shape',
                    real_life_name='',gta_name='',game_name='GTA',confidence='low',
                    source_urls=[],moment_ids=[moment])
    cars=[vehicle('blue low-profile car','blue'),vehicle('yellow coupe','yellow')]
    result={'vehicle_identity':{k:v for k,v in cars[0].items() if k!='moment_ids'},
            'vehicle_identities':cars,'subject_scope':'multiple_vehicles',
            'instruction_reading':'All cars at the location.',
            'map_location':dict(area_name='',evidence_text='',landmarks=[],reference_moment_ids=[],
                                navigable=True,source_bounds=[0,0,1,1])}
    monkeypatch.setattr('guideforge.car_evidence.extract_frame',lambda *args:None)
    ctx=SimpleNamespace(config=SimpleNamespace(llm=SimpleNamespace(max_images=8)),
        logger=logging.getLogger('test'),complete=lambda *a,**kw:LLMResult('',result,'fixture',{}),
        stage_dir=lambda name:tmp_path,previous=lambda name:SimpleNamespace(files={'text':transcript.name}))
    data={'topic':'Cars','game_context':'GTA','key_moments':[
        dict(id='blue',kind='gameplay',time_s=1,description='Blue car'),
        dict(id='yellow',kind='gameplay',time_s=2,description='Yellow car')]}
    assert refine_car_evidence(ctx,data,tmp_path/'source.mp4',tmp_path,4,style['visual.json']['guide'])==[]
    assert len(data['vehicle_identities'])==2


def test_descriptive_vehicle_wording_can_be_reordered() -> None:
    settings={'source_vehicles':[{'name':'Dark car with raised panel','evidence':'none'}],
              'subject_scope':'multiple_vehicles'}
    assert narration_problems({'beats':[{'text':'Look for the dark raised-panel car.'}]},settings)==[]
    assert narration_problems({'beats':[{'text':'Look for the yellow car.'}]},settings)


def test_coverage_repair_preserves_opening_map_and_beats() -> None:
    from guideforge.car_guide import repair_vehicle_coverage, vehicle_coverage_problems
    frames=[{'id':'hero','kind':'gameplay'},{'id':'map','kind':'map'},
            {'id':'group','kind':'gameplay'},{'id':'other','kind':'gameplay'}]
    source={'subject_scope':'multiple_vehicles','vehicle_identities':[
        {'name':'Alpha','moment_ids':['hero']},{'name':'Beta','moment_ids':['group']},
        {'name':'Gamma','moment_ids':['group','other']}]}
    plan={'scenes':[{'beat_ids':[str(i)],'visual':{'key_frame_id':frame}}
                    for i,frame in enumerate(['hero','map','hero'])]}
    fixed=repair_vehicle_coverage(plan,frames,source,{'beats':[]})
    assert vehicle_coverage_problems(fixed,frames,source)==[]
    assert fixed['scenes'][0]['visual']['key_frame_id']=='hero'
    assert fixed['scenes'][1]['visual']['key_frame_id']=='map'
    assert [s['beat_ids'] for s in fixed['scenes']]==[['0'],['1'],['2']]
