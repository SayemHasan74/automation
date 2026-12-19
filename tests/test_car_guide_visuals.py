"""Small offline check of the source-faithful car pipeline; no video render."""
import json
import shutil
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from guideforge.paths import repo_root
from guideforge.core.jobs import create_job
from guideforge.core.pipeline import run_job
from guideforge.core.registry import get_stages
from guideforge.job_runtime import open_job
from guideforge.render_manifest import build_manifest
from guideforge.car_guide import crop_source,refine_maps
from guideforge.image_references import generate_with_fallback
from guideforge.errors import ImageReferenceError,ImageError


def test_car_source_frames_maps_layout_and_rejection(workspace,monkeypatch):
    root,cfg=workspace
    target=root/'style/profiles/car-guide'
    shutil.copytree(repo_root()/'style/profiles/car-guide',target)
    shutil.copyfile(repo_root()/'assets/fonts/space_grotesk_bold.woff',root/'assets/fonts/space_grotesk_bold.woff')
    (root/'assets/backgrounds').mkdir(parents=True)
    shutil.copyfile(repo_root()/'assets/backgrounds/sunset_palms.png',root/'assets/backgrounds/sunset_palms.png')
    cfg.video.vertical.width=180;cfg.video.vertical.height=320
    cfg.images.gen_vertical=(128,224)
    job=create_job('https://example.test/car-location',style='car-guide',config=cfg,root=root)
    assert run_job(job,up_to='voice',config=cfg,root=root)!='failed'
    with open_job(job,config=cfg,root=root) as ctx:
        directory=ctx.stage_dir('understand')
        path=directory/ctx.previous('understand').files['json']
        info=json.loads(path.read_text(encoding='utf-8'))
        originals=[]
        for index in range(4):
            name=f'map_{index}'
            image=np.random.default_rng(index).integers(0,256,(80,160,3),dtype=np.uint8)
            output=directory/'frames'/f'key_{name}.jpg';Image.fromarray(image).save(output)
            originals.append(output)
            info['key_moments'].append({'id':name,'time_s':index+2,'description':'Actual map zoom level','importance':5,'needs_screenshot':True,'kind':'map','zoom_rank':index})
            ctx.previous('understand').files[f'key_{index+2}']=output.relative_to(directory).as_posix()
            ctx.previous('understand').files['source_frame_'+name]=output.relative_to(directory).as_posix()
        path.write_text(json.dumps(info),encoding='utf-8')
        plan_path=ctx.stage_dir('scene_plan')/'scene_plan.json'
        plan=json.loads(plan_path.read_text(encoding='utf-8'))
        plan['scenes'][0]['visual']['key_frame_id']='map_0'
        plan['scenes'][0]['visual']['map_reference_ids']=['map_0','map_2','map_3']
        plan['scenes'][0]['est_seconds']=10
        plan_path.write_text(json.dumps(plan),encoding='utf-8')
        ctx.directories['visuals']=ctx.job_dir/'08_visuals/v1';ctx.stage_dir('visuals').mkdir(parents=True)
        stage=next(s for s in get_stages() if s.name=='visuals')
        result=stage.run(ctx);ctx.results['visuals']=result
        visuals=json.loads((ctx.stage_dir('visuals')/'visuals.json').read_text(encoding='utf-8'))
        assert visuals['scenes'][0]['kind']=='source_map'
        for relative in visuals['scenes'][0]['source_map_files']:
            with Image.open(ctx.stage_dir('visuals')/relative) as saved:
                assert any(np.array_equal(np.asarray(Image.open(original)),np.asarray(saved)) for original in originals)
        assert all(not row['fallback_text_only'] for row in visuals['scenes'])
        ctx.directories['render']=ctx.job_dir/'09_render/v1';ctx.stage_dir('render').mkdir(parents=True)
        visuals['scenes'][0]['source_map_clip']='old_missing_zoom.mp4'
        (ctx.stage_dir('visuals')/'visuals.json').write_text(json.dumps(visuals),encoding='utf-8')
        manifest=build_manifest(ctx)
        assert len(manifest['scenes'][0]['map_images'])==3
        assert 'map_video' not in manifest['scenes'][0]
        assert 'map_video' not in manifest['scenes'][0]
        assert manifest['style']['background']['active'].endswith('sunset_palms.png')
        guide=manifest['style']['guide']
        assert guide['headline_top_pct']+guide['headline_height_pct']<guide['frame_top_pct']
        assert guide['frame_top_pct']+guide['frame_height_pct']<guide['caption_top_pct']
        assert manifest['style']['captions']['style']=='flat'
        assert manifest['style']['guide']['presentation']['template']=='stacked_editorial'
        assert 'guide_card' in manifest['scenes'][0]
        monkeypatch.setattr('guideforge.car_guide.review_image',lambda *args:{'faithful':False,'issues':['The car and location changed.']})
        with pytest.raises(ImageError,match='No unrelated fallback'):
            stage.run(ctx)


def test_strict_references_never_drop_to_text_and_crop_preserves_bounds(tmp_path,monkeypatch):
    calls=[]
    def rejected(**kwargs):
        calls.append(kwargs['reference']);raise ImageReferenceError('Unsupported reference')
    source=tmp_path/'source.png'
    Image.new('RGB',(200,400),'purple').save(source)
    crop_source(source,[0,.25,1,.5])
    with Image.open(source) as image:assert image.size==(200,100)
    for variant in ('preserve:0','redraw:0'):
        calls.clear()
        with pytest.raises(ImageReferenceError):
            generate_with_fallback(rejected,reference=source,style_references=[],variant=variant)
        assert calls==[source]

    from types import SimpleNamespace
    from guideforge.providers.base import LLMResult
    settings=json.loads((repo_root()/'style/profiles/car-guide/visual.json').read_text(encoding='utf-8'))['guide']
    sample={'id':'map','time_s':2,'description':'Real map with location pin','importance':5,'needs_screenshot':True,'kind':'map','zoom_rank':0,'source_bounds':[0,0,1,1],'shot_role':'map','vehicle_visibility':'none','quality_score':5,'map_marker_visible':True}
    data={'key_moments':[sample.copy()]}
    def extract(video,time,path):
        path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,path)
    monkeypatch.setattr('guideforge.media.extract_frame',extract)
    def complete(*args,**kwargs):
        schema=kwargs['schema']
        item=schema['properties']['views']['items']
        assert item['properties']['kind']=={'type':'string','const':'map'}
        assert set(item['required'])==set(item['properties'])
        def typed_literals(value):
            if isinstance(value,dict):
                if 'const' in value or 'enum' in value:assert 'type' in value,value
                for nested in value.values():typed_literals(nested)
            elif isinstance(value,list):
                for nested in value:typed_literals(nested)
        typed_literals(schema)
        return LLMResult('',{'views':[sample],'zoom':{'has_zoom':False,'start_s':2,'end_s':2,'source_bounds':[0,0,1,1]}},'fake',{})
    ctx=SimpleNamespace(config=SimpleNamespace(understand=SimpleNamespace(sheet_cols=3,sheet_rows=2),llm=SimpleNamespace(max_images=4,image_max_side=512)),complete=complete)
    assert refine_maps(ctx,data,source,tmp_path,10,settings)==[]
    assert {item['id'] for item in data['key_moments']} >= {'map', 'source_map_1'}
    assert len(list((tmp_path/'map_scan').glob('map_sample_*.jpg')))>4
