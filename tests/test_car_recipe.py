"""Basic reusable-profile and muted-map-clip checks; no network or real tools."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from guideforge.paths import repo_root
from guideforge.core.jobs import create_job
from guideforge.core.hashing import load_style
from guideforge.prompts import render_prompt
from guideforge.car_guide import make_map_clip


def test_car_selection_loads_recipe_fresh_for_each_job(workspace) -> None:
    root,cfg=workspace
    profile=root/'style/profiles/car-guide'
    shutil.copytree(repo_root()/'style/profiles/car-guide',profile)
    first=create_job('https://example.test/first-car',style='car-guide',config=cfg,root=root)
    before=json.loads((root/'data/jobs'/first/'job.json').read_text(encoding='utf-8'))
    rules=profile/'style_guide.md'
    rules.write_text(rules.read_text(encoding='utf-8')+'\nOWNER EDIT FOR FUTURE CAR GUIDES\n',encoding='utf-8')
    second=create_job('https://example.test/second-car',style='car-guide',config=cfg,root=root)
    after=json.loads((root/'data/jobs'/second/'job.json').read_text(encoding='utf-8'))
    assert before['style_hash']!=after['style_hash']
    assert after['config']['style']['active']=='car-guide'
    style,_=load_style(root/'style','car-guide')
    ctx=SimpleNamespace(root=root,style=style,job_dir=root/'data/jobs'/second)
    contract=json.loads((root/'config/prompt_variables.json').read_text(encoding='utf-8'))
    variables={name:'' for name in contract['understand.md']}
    prompt=render_prompt('understand',ctx,**variables)
    assert 'OWNER EDIT FOR FUTURE CAR GUIDES' in prompt
    assert 'Reusable car-location video recipe' in prompt
    assert '/Users/' not in style['style_guide.md']


def test_source_map_zoom_is_muted_slowed_and_held(tmp_path,monkeypatch) -> None:
    folders={name:tmp_path/name for name in ('understand','ingest','voice','visuals')}
    for folder in folders.values():folder.mkdir()
    (folders['understand']/'map_zoom.json').write_text(json.dumps({'has_zoom':True,'start_s':1,'end_s':3,'source_bounds':[0,0,1,1]}),encoding='utf-8')
    (folders['voice']/'timeline.json').write_text(json.dumps({'scenes':[{'id':'map','start_ms':0,'end_ms':4000}]}),encoding='utf-8')
    cfg=SimpleNamespace(video=SimpleNamespace(fps=30),render=SimpleNamespace(timeout_sec=30))
    ctx=SimpleNamespace(config=cfg,stage_dir=lambda name:folders[name],previous=lambda name:SimpleNamespace(data={'width':200,'height':100},files={'video':'source.mp4'}))
    commands=[]
    def run(args,**kwargs):
        commands.append(args);Path(args[-1]).write_bytes(b'local test fixture')
    monkeypatch.setattr('guideforge.media.tool',lambda name:name)
    monkeypatch.setattr('guideforge.subprocess_utils.run_command',run)
    path,warnings=make_map_clip(ctx,'map',folders['visuals'],{'map_mode':'auto','map_final_hold_seconds':1.5,'map_max_speed':1.25})
    assert path=='map_zoom.mp4' and not warnings
    args=commands[0]
    assert '-an' in args
    filters=args[args.index('-vf')+1]
    assert 'setpts=1.25000000' in filters and 'tpad=stop_mode=clone' in filters
