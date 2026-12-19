from __future__ import annotations
import json
from copy import deepcopy
from contextlib import closing
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import jsonschema
import pytest
from rich.console import Console
from guideforge.claim_checks import filter_claims,cancellation_reason,select_claims
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.db.connection import connect
from guideforge.errors import ValidationFailure
from guideforge.motion_vocab import load_vocab,validate_vocab,build_scene_plan_schema
from guideforge.part4_artifacts import owner_inputs,draft_with_repair
from guideforge.part4_fake import fake_claims,fake_script,fake_scene_plan
from guideforge.providers.base import LLMResult
from guideforge.providers.llm.fake import FakeLLM
from guideforge.scene_checks import check_scene_plan
from guideforge.script_checks import check_script,word_targets,word_count,validation_config,shared_phrases,hook_problems,speakability_problems
from guideforge.schemas import load_schema
from guideforge.script_inspect import inspect_script


def test_word_targets_and_fixture(workspace: Any) -> None:
    _,cfg=workspace
    assert word_targets(cfg)==(117,100,134)
    script=fake_script()
    assert word_count(' '.join(b['text'] for b in script['beats']))==44
    assert check_script(script,fake_claims(),'','',validation_config(cfg,True))==[]


@pytest.mark.parametrize('case',['hook','closer','tips','ids','claim_missing','claim_unknown','hook_length','opener','length','seconds','emoji','hashtag','link','markup','mention','symbols','originality','emphasis_count','emphasis_missing'])
def test_script_rules_fail(case: str,workspace: Any) -> None:
    _,cfg=workspace
    cfg=validation_config(cfg,True)
    draft=fake_script(); source=''
    if case=='hook': draft['beats'][0]['kind']='tip'
    elif case=='closer': draft['beats'][-1]['kind']='tip'
    elif case=='tips': draft['beats'].pop(2)
    elif case=='ids': draft['beats'][1]['id']=draft['beats'][0]['id']
    elif case=='claim_missing': draft['beats'][1]['claim_ids']=[]
    elif case=='claim_unknown': draft['beats'][1]['claim_ids']=['unknown']
    elif case=='hook_length': draft['beats'][0]['text']='A useful route '+ 'saves '*13
    elif case=='opener': draft['beats'][0]['text']='Hey, cut wasted driving with a smarter route.'
    elif case=='length': draft['beats'][1]['text']+=' longer '*50
    elif case=='seconds': cfg.video.max_seconds=1
    elif case=='emoji': draft['beats'][1]['text']+=' 🚗'
    elif case=='hashtag': draft['beats'][1]['text']+=' #route'
    elif case=='link': draft['beats'][1]['text']+=' https://example.test'
    elif case=='markup': draft['beats'][1]['text']+=' *route*'
    elif case=='mention': draft['beats'][1]['text']+=' @player'
    elif case=='symbols': draft['beats'][1]['text']+=' 20%'
    elif case=='originality': source='Choose your next objective before'
    elif case=='emphasis_count': draft['beats'][1]['emphasis_words']=['Choose','your','next','objective']
    elif case=='emphasis_missing': draft['beats'][1]['emphasis_words']=['unspoken']
    assert check_script(draft,fake_claims(),source,'',cfg)


def test_exact_originality_boundary() -> None:
    assert shared_phrases('one two three four five six',['one two three four seven'],4)==[]
    assert shared_phrases('one two three four five six',['ONE, two three four five'],4)==['one two three four five']
    assert shared_phrases('one two three four five',['one two three','four five'],4)==[]


@pytest.mark.parametrize('opener',["Hey!","HI,","Hello","What's up","whats up","welcome","guys","so today","in this video","today I","today we"])
def test_banned_openers(opener: str,workspace: Any) -> None:
    _,cfg=workspace
    assert hook_problems(opener+' find a route',cfg)
    assert not hook_problems('Find a better route',cfg)


@pytest.mark.parametrize('text',['word_thing','www.example.test','`route`','$50','✂','🔥','@friend'])
def test_speakability(text: str) -> None:
    assert speakability_problems(text)
    assert not speakability_problems('Earn fifty dollars at twenty percent with 3 steps.')


def test_vocab_schema(workspace: Any) -> None:
    root,_=workspace
    vocab=load_vocab(root)
    assert validate_vocab(vocab)==[]
    schema=build_scene_plan_schema(vocab)
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema['properties']['scenes']['items']['properties']['camera']['properties']['move']['enum']==vocab['camera_moves']
    vocab['camera_moves'].append('new_move')
    assert 'new_move' in build_scene_plan_schema(vocab)['properties']['scenes']['items']['properties']['camera']['properties']['move']['enum']
    vocab['camera_moves'].append('new_move')
    assert validate_vocab(vocab)
    vocab.pop('layouts'); assert validate_vocab(vocab)


@pytest.mark.parametrize('case',['count','coverage','duplicate_beat','order','empty','first_hook','seconds_long','seconds_short','enum','key_missing','duplicate_key','key_wrong_source','prompt_short','banned','quote','image_text','stack_count','stack_words','depth','no_headline','no_text','not_narration','sentence','emphasis'])
def test_scene_rules_fail(case: str,workspace: Any) -> None:
    root,cfg=workspace
    cfg=validation_config(cfg,True)
    script=fake_script(); plan=fake_scene_plan(script)
    scenes=plan['scenes']; key_ids={'map'}
    if case=='count': scenes.pop()
    elif case=='coverage': scenes[1]['beat_ids']=[]
    elif case=='duplicate_beat': scenes[1]['beat_ids']=['hook']
    elif case=='order': scenes[1]['beat_ids'],scenes[2]['beat_ids']=scenes[2]['beat_ids'],scenes[1]['beat_ids']
    elif case=='empty': scenes[2]['beat_ids']=[]
    elif case=='first_hook': scenes[0]['beat_ids']=['route']
    elif case=='seconds_long': script['beats'][1]['text']+=' additional '*30
    elif case=='seconds_short': script['beats'][-1]['text']='Go'
    elif case=='enum': scenes[0]['camera']['move']='not_allowed'
    elif case=='key_missing': scenes[0]['visual'].update(source='key_frame_restyle',key_frame_id='absent')
    elif case=='duplicate_key':
        for scene in scenes[:2]: scene['visual'].update(source='key_frame_restyle',key_frame_id='map')
    elif case=='key_wrong_source': scenes[0]['visual']['key_frame_id']='map'
    elif case=='prompt_short': scenes[0]['visual']['image_prompt']='A city'
    elif case=='banned': scenes[0]['visual']['image_prompt']+=' with a LOGO'
    elif case=='quote': scenes[0]['visual']['image_prompt']+=' "anything"'
    elif case=='image_text': scenes[0]['visual']['image_prompt']+=' with readable lettering'
    elif case=='stack_count': scenes[1]['text_stack']*=4
    elif case=='stack_words': scenes[1]['text_stack'][0]['text']='choose your next objective before leaving'
    elif case=='depth':
        scenes[1]['text_stack'].append(deepcopy(scenes[1]['text_stack'][0]))
        scenes[1]['text_stack'][1]['emphasis']=False
    elif case=='no_headline': scenes[0]['text_stack'][0]['role']='keyword'
    elif case=='no_text': scenes[0]['text_stack']=[]
    elif case=='not_narration': scenes[1]['text_stack'][0]['text']='Helicopter'
    elif case=='sentence': scenes[1]['text_stack'][0]['text']='Choose your next objective.'
    elif case=='emphasis':
        item=deepcopy(scenes[1]['text_stack'][0]);item['depth_layer']=1;scenes[1]['text_stack'].append(item)
    assert check_scene_plan(plan,script,cfg,load_vocab(root),key_ids)[1]


def test_scene_clipping_math_variety_and_validity(workspace: Any) -> None:
    root,cfg=workspace
    script=fake_script(); plan=fake_scene_plan(script)
    valid,problems,warnings=check_scene_plan(plan,script,cfg,load_vocab(root),set())
    assert not problems and not warnings
    assert valid['scenes'][0]['est_seconds']==word_count(script['beats'][0]['text'])/2.6
    for scene in plan['scenes']:
        scene['camera'].update(move='static',intensity=2)
        scene['transition_out']='fade'
    clipped,problems,warnings=check_scene_plan(plan,script,cfg,load_vocab(root),set())
    assert not problems and len(warnings)==8
    assert clipped['scenes'][0]['camera']['intensity']==1
    assert plan['scenes'][0]['camera']['intensity']==2


@pytest.mark.parametrize('verdict,confidence,kind,could_search,expected,unverified',[
 ('confirmed','low','tip',True,1,False),('unverifiable','high','tip',True,1,True),('unverifiable','low','tip',True,0,False),('contradicted','high','tip',True,0,False),('confirmed','high','opinion',True,0,False),('confirmed','high','other',True,0,False),('confirmed','high','tip',False,1,True),('confirmed','low','tip',False,0,False)])
def test_claim_filter(verdict: str,confidence: str,kind: str,could_search: bool,expected: int,unverified: bool,workspace: Any) -> None:
    _,cfg=workspace
    claim={**fake_claims()[0],'confidence':confidence,'type':kind}
    raw={'could_search':could_search,'checked':[{'claim_id':claim['id'],'verdict':verdict,'note':'test','source_urls':['https://example.test/source']}],'extra_context':[]}
    usable,dropped,warnings=filter_claims([claim],raw,cfg)
    assert len(usable)==expected and len(dropped)==1-expected
    if usable: assert usable[0]['unverified']==unverified
    assert bool(warnings)==(not could_search)
    cfg.factcheck.allow_unverified_high_confidence=False
    if verdict=='unverifiable' or not could_search:
        assert not filter_claims([claim],raw,cfg)[0]


def test_claim_selection_and_cancellation(workspace: Any) -> None:
    _,cfg=workspace
    claims=fake_claims();claims[0]['confidence']='low'
    assert select_claims(claims,1)[0]['id']=='cover'
    assert cancellation_reason({'risk_flags':['none']},2,cfg)=='Not enough verified tips (2 usable, need 3)'
    for flag in ['mod_or_cheat_tool','real_world_harm','explicit_content']:
        assert cancellation_reason({'risk_flags':[flag]},3,cfg)=='Blocked by risk flag: '+flag


def test_one_repair_then_fail_and_success() -> None:
    calls=[]
    def complete(task: str,prompt: str,**kwargs: Any) -> LLMResult:
        calls.append(prompt)
        return LLMResult('{}',{},'',{})
    ctx=SimpleNamespace(complete=complete)
    with pytest.raises(ValidationFailure,match='bad draft'):
        draft_with_repair(ctx,'script','ORIGINAL',load_schema('script'),lambda _:['bad draft'])
    assert len(calls)==2 and calls[1].startswith('ORIGINAL') and 'Your previous draft failed these checks:' in calls[1]
    checks=iter([['repair this'],[]]);calls.clear()
    assert draft_with_repair(ctx,'script','ORIGINAL',load_schema('script'),lambda _:next(checks))=={}
    assert len(calls)==2


def test_owner_files_are_fresh(workspace: Any) -> None:
    root,_=workspace
    assert owner_inputs(root,'script')==('','')
    (root/'notes.txt').write_text('first',encoding='utf-8')
    (root/'redo').mkdir();(root/'redo/script.txt').write_text('shorter',encoding='utf-8')
    assert owner_inputs(root,'script')==('first','shorter')
    (root/'notes.txt').write_text('second',encoding='utf-8')
    assert owner_inputs(root,'script')[0]=='second'


def test_fake_stages_do_not_call_provider_and_hand_edits_work(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    original=FakeLLM.complete
    def guarded(self: Any,task: str,*args: Any,**kwargs: Any) -> LLMResult:
        assert task not in {'factcheck','script','scene_plan'}
        return original(self,task,*args,**kwargs)
    monkeypatch.setattr(FakeLLM,'complete',guarded)
    job=create_job('https://example.test/p4',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,up_to='scene_plan')=='queued'
    folder=root/'data/jobs'/job
    script_path=folder/'05_script/v1/script.json'
    script=json.loads(script_path.read_text(encoding='utf-8'))
    script['beats'][0]['text']='Cut pointless driving with a smarter route.'
    script_path.write_text(json.dumps(script),encoding='utf-8')
    (folder/'05_script/v1/script.txt').write_text('This edit is not authoritative',encoding='utf-8')
    plan_path=folder/'06_scene_plan/v1/scene_plan.json'
    plan=json.loads(plan_path.read_text(encoding='utf-8'));plan['scenes'][0]['camera']['intensity']=2
    plan_path.write_text(json.dumps(plan),encoding='utf-8')
    assert inspect_script(job,cfg,Console(file=StringIO()),root=root)==0
    assert json.loads(plan_path.read_text(encoding='utf-8'))['scenes'][0]['camera']['intensity']==1
    assert 'pointless' in (folder/'05_script/v1/script.txt').read_text(encoding='utf-8')
    assert run_job(job,config=cfg,root=root,from_stage='voice')=='awaiting_review'
    voice=json.loads((folder/'07_voice/v1/result.json').read_text(encoding='utf-8'))
    assert any(item['word']=='pointless' for item in voice['data']['words'])
    packages=json.loads((folder/'11_packaging/v1/result.json').read_text(encoding='utf-8'))['data']['packages']
    assert all(package['hook']==script['beats'][0]['text'] and package['caption'].splitlines()[0]==package['hook'] for package in packages)
    (folder/'notes.txt').write_text('Use simpler language.',encoding='utf-8')
    run_job(job,config=cfg,root=root,up_to='scene_plan')
    assert (folder/'05_script/v2/.done').exists() and (folder/'06_scene_plan/v2/.done').exists()
    assert (folder/'04_research_factcheck/v2/.done').exists()
    assert (folder/'03_understand/v2/.done').exists()


def test_risk_and_insufficient_claims_stop_pipeline(workspace: Any) -> None:
    root,cfg=workspace
    cfg.factcheck.min_usable_claims=4
    job=create_job('https://example.test/insufficient',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root,up_to='scene_plan')=='cancelled'
    assert not (root/'data/jobs'/job/'05_script').exists()
    cfg.factcheck.min_usable_claims=3
    job=create_job('https://example.test/risk',config=cfg,root=root)
    run_job(job,config=cfg,root=root,up_to='understand')
    path=root/'data/jobs'/job/'03_understand/v1/understand.json'
    data=json.loads(path.read_text(encoding='utf-8'));data['risk_flags']=['mod_or_cheat_tool']
    path.write_text(json.dumps(data),encoding='utf-8')
    assert run_job(job,config=cfg,root=root,up_to='scene_plan')=='cancelled'
    with closing(connect(root/'data/guideforge.db')) as db:
        assert db.execute('SELECT error FROM jobs WHERE id=?',(job,)).fetchone()[0]=='Blocked by risk flag: mod_or_cheat_tool'


@pytest.mark.codex_stub
def test_repair_with_codex_process_stub(workspace: Any,monkeypatch: Any) -> None:
    import os
    import sys
    from guideforge.providers.llm.codex_cli import CodexCLI,process_state
    root,cfg=workspace
    cfg=validation_config(cfg,True)
    cfg.llm.provider='codex_cli'
    fakes=Path(__file__).parent/'fakes'
    monkeypatch.setenv('PATH',str(fakes)+os.pathsep+os.environ.get('PATH',''))
    monkeypatch.setenv('GUIDEFORGE_STUB_PYTHON',sys.executable)
    record=root/'codex-record.jsonl'
    monkeypatch.setenv('STUB_CODEX_RECORD',str(record))
    invalid=fake_script();invalid['beats'][0]['kind']='tip'
    monkeypatch.setenv('STUB_CODEX_RESPONSE',json.dumps(invalid))
    process_state.cache_clear()
    provider=CodexCLI(config=cfg,root=root)
    ctx=SimpleNamespace(complete=provider.complete)
    try:
        with pytest.raises(ValidationFailure):
            draft_with_repair(ctx,'script','Initial prompt',load_schema('script'),lambda draft:check_script(draft,fake_claims(),'','',cfg))
        calls=[r for line in record.read_text(encoding='utf-8').splitlines() if (r:=json.loads(line))['command']=='exec']
        assert len(calls)==2 and 'Your previous draft failed these checks:' in calls[1]['stdin']
    finally:
        process_state.cache_clear()


def test_clipping_warning_does_not_invalidate_resume(workspace: Any,monkeypatch: Any) -> None:
    root,cfg=workspace
    import guideforge.stages.s06_scene_plan as stage_module
    original=stage_module.fake_scene_plan
    def clipped_fixture(script: dict) -> dict:
        result=original(script)
        result['scenes'][0]['camera']['intensity']=2
        return result
    monkeypatch.setattr(stage_module,'fake_scene_plan',clipped_fixture)
    job=create_job('https://example.test/clipped',config=cfg,root=root)
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    assert run_job(job,config=cfg,root=root)=='awaiting_review'
    folder=root/'data/jobs'/job
    assert not (folder/'07_voice/v2').exists()
    assert 'Clipped camera intensity' in (folder/'06_scene_plan/v1/scene_plan.md').read_text(encoding='utf-8')
