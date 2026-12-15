"""Car guides can proceed with one usable source fact."""
from guideforge.config import load_config
from guideforge.claim_checks import cancellation_reason
from guideforge.script_checks import validation_config
from guideforge.paths import repo_root


def test_car_guide_needs_one_fact_and_one_tip() -> None:
    cfg=load_config(repo_root())
    cfg.style.active='car-guide'
    understanding={'risk_flags':['none']}
    assert cancellation_reason(understanding,1,cfg) is None
    assert cancellation_reason(understanding,2,cfg) is None
    assert cancellation_reason(understanding,0,cfg)=='Not enough verified tips (0 usable, need 1)'
    assert validation_config(cfg).script.min_tips==1
    assert cfg.script.min_tips==3
    assert cancellation_reason({'risk_flags':['mod_or_cheat_tool']},1,cfg)


def test_other_guides_keep_their_minimum() -> None:
    cfg=load_config(repo_root())
    cfg.style.active='default'
    assert cancellation_reason({'risk_flags':['none']},2,cfg)=='Not enough verified tips (2 usable, need 3)'
    assert validation_config(cfg).script.min_tips==3


def test_short_script_triggers_new_calls_with_source_images() -> None:
    from copy import deepcopy
    from types import SimpleNamespace
    from guideforge.part4_artifacts import draft_with_repair
    from guideforge.part4_fake import fake_script,fake_claims
    from guideforge.script_checks import check_script,word_count
    from guideforge.providers.base import LLMResult
    cfg=load_config(repo_root());cfg.style.active='car-guide'
    short=fake_script();short['beats'][1]['text']+=' '+' '.join(['carefully']*48)
    assert word_count(' '.join(beat['text'] for beat in short['beats']))==92
    valid=deepcopy(short);valid['beats'][1]['text']+=' '+' '.join(['carefully']*25)
    calls=[]
    def complete(task,prompt,**options):
        calls.append((prompt,options))
        return LLMResult('',short if len(calls)<3 else valid,'fake',{})
    images=[repo_root()/'assets/backgrounds/sunset_palms.png']
    result=draft_with_repair(SimpleNamespace(complete=complete),'script','Source-grounded script',{},lambda value:check_script(value,fake_claims(),'','',validation_config(cfg)),repair_attempts=cfg.script.repair_attempts,images=images)
    assert result==valid and len(calls)==3
    assert len({prompt for prompt,_ in calls})==3
    assert all(options['images']==images for _,options in calls)
    assert 'Total spoken words 92' in calls[1][0]
