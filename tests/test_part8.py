"""Scheduling, portable fonts and bounded text fallback without service calls."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import pytest
from guideforge.fonts import resolve_font,missing_glyphs,add_font,set_font,list_fonts
from guideforge.text_schedule import schedule_text_items
from guideforge.errors import GuideForgeError,RenderError
from guideforge.core.registry import get_stages
from guideforge.render_manifest import build_manifest,validate_manifest
from guideforge.render import render_video
from test_part7 import render_context,node_stub


def item(text: str,role: str = 'keyword') -> dict:
    return {'text':text,'role':role,'depth_layer':0,'enter':'rise','exit':'fade','emphasis':False}


def test_schedule_match_partial_stagger_and_hook() -> None:
    scene={'id':'s1','start_f':30,'end_f':160,'text_stack':[item('orange container'),item('check your position'),item('not spoken')]}
    words=[{'word':w,'start_f':f,'scene_id':'s1'} for w,f in [('orange,',50),('container',58),('check',70),('the',80),('position',90)]]
    result=schedule_text_items(scene,words,30,14,10)
    assert [r['appear_f'] for r in result]==[47,67,48]
    assert all(r['exit_start_f']==150 for r in result)
    scene['start_f']=0;scene['text_stack']=[item('orange container','headline')]
    assert schedule_text_items(scene,words,30,14,10)[0]['appear_f']==2


def test_short_cap_and_no_exit() -> None:
    scene={'id':'s','start_f':50,'end_f':60,'text_stack':[item('one'),item('two')]}
    result=schedule_text_items(scene,[],30,14,10)
    assert [r['appear_f'] for r in result]==[52,52]
    assert all(r['exit_start_f']==60 for r in result)
    scene['end_f']=90;scene['text_stack']=[item('unmatched')]*8
    result=schedule_text_items(scene,[],30,14,10)
    assert result[-1]['appear_f']==70 and result[-1]['exit_start_f']==90


def test_font_selection_profile_and_missing_glyphs(workspace: Any) -> None:
    root,cfg=workspace;style={'fonts':{'heading':'','body':''}}
    default=resolve_font('heading',style,root=root)
    assert default.suffix=='.woff' and default.read_bytes()[:4]==b'wOFF'
    assert missing_glyphs(default,'é漢')==['漢']
    added=add_font(default,'my font.woff',root=root)
    with pytest.raises(GuideForgeError,match='--force'):add_font(default,'my font.woff',root=root)
    add_font(default,'my font.woff',force=True,root=root)
    from guideforge.styles import new_profile
    new_profile('custom',root=root);set_font('heading',added.name,'custom',root=root)
    assert list_fonts('custom',root=root)['heading']=='my font.woff'
    assert list_fonts(root=root)['heading']=='default_heading.woff'
    set_font('heading','default','custom',root=root)
    assert list_fonts('custom',root=root)['heading']=='default_heading.woff'
    with pytest.raises(GuideForgeError,match='assets'):set_font('body','unknown.ttf',root=root)
    with pytest.raises(GuideForgeError,match='WOFF2'):resolve_font('heading',{'fonts':{'heading':'font.woff2'}},root=root)


def test_manifest_words_fonts_scheduling_and_warning(workspace: Any) -> None:
    root,cfg=workspace;ctx=render_context(root,cfg)
    try:
        file=ctx.stage_dir('scene_plan')/'scene_plan.json';plan=json.loads(file.read_text(encoding='utf-8'))
        plan['scenes'][0]['text_stack']=[item('漢 route','headline')]
        file.write_text(json.dumps(plan),encoding='utf-8');warnings=[]
        data=build_manifest(ctx,warnings=warnings);validate_manifest(data)
        assert data['words'][0]['word']=='route' and data['words'][0]['start_f']==0
        assert set(data['fonts'])=={'heading','body'}
        for path in data['fonts'].values():
            font=ctx.stage_dir('render')/'public'/path
            assert font.is_file() and not font.is_symlink()
        assert data['scenes'][0]['text_stack'][0]['appear_f']==2
        assert any('漢' in w for w in warnings)
    finally:ctx.db.close()


def test_render_stage_contract_version_bumped() -> None:
    assert int(get_stages()[8].version)>=3


@pytest.mark.render_stub
def test_font_failure_chain_on_stub_node(node_stub: Any,monkeypatch: Any) -> None:
    root,cfg,path=node_stub
    path.write_text(json.dumps({'style':{'captions':{'style':'pop3d'},'text3d':{}}}),encoding='utf-8')
    monkeypatch.setenv('STUB_NODE_TEXT_FAILURES','2')
    import guideforge.render as renderer
    monkeypatch.setattr(renderer,'probe_output',lambda *a,**kw:{})
    result=render_video(path,root/'public',root/'text.mp4',config=cfg,root=root)
    calls=json.loads((root/'node_calls.json').read_text(encoding='utf-8'))
    assert len(calls)==3 and len(result.warnings)==2
    assert 'captions rendered flat' in result.warnings[0] and 'all text items rendered flat' in result.warnings[1]
    data=json.loads(path.read_text(encoding='utf-8'));assert data['style']['captions']['style']=='flat' and data['style']['text3d']['flat']


@pytest.mark.render_stub
def test_font_failure_does_not_retry_forever(node_stub: Any,monkeypatch: Any) -> None:
    root,cfg,path=node_stub;path.write_text('{"style":{"captions":{"style":"pop3d"},"text3d":{}}}',encoding='utf-8')
    monkeypatch.setenv('STUB_NODE_TEXT_FAILURES','5')
    with pytest.raises(RenderError,match='glyph'):render_video(path,root/'public',root/'none.mp4',config=cfg,root=root)
    assert len(json.loads((root/'node_calls.json').read_text(encoding='utf-8')))==3


def test_version_bump_reexecutes_only_render(workspace: Any) -> None:
    from guideforge.core.jobs import create_job
    from guideforge.core.pipeline import run_job
    from guideforge.db.connection import connect
    root,cfg=workspace;job=create_job('https://youtu.be/VERSIONP8XX',config=cfg,root=root)
    old=get_stages();old[8].version='1'
    run_job(job,up_to='render',config=cfg,root=root,stages=old)
    run_job(job,up_to='render',config=cfg,root=root)
    with connect(root/'data/guideforge.db') as db:
        assert db.execute("SELECT COUNT(*) FROM job_stages WHERE job_id=? AND stage='render'",(job,)).fetchone()[0]==2
        assert db.execute("SELECT COUNT(*) FROM job_stages WHERE job_id=? AND stage='script'",(job,)).fetchone()[0]==1
