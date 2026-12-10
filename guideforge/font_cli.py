"""Owner font commands and an actual angled, extruded glyph inspection still."""
import json
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4
from guideforge.config import Config
from guideforge.paths import repo_root,ensure_data
from guideforge.fonts import list_fonts,add_font,set_font,resolve_font
from guideforge.motion_demo import build_demo
from guideforge.render import render_still
from guideforge.platform_utils import atomic_text


def fonts_command(args: Any,config: Config,console: Any) -> int:
    root=repo_root()
    if args.action=='list':
        fonts=list_fonts(config.style.active,root=root)
        console.print(f"Heading: {fonts['heading']}; body: {fonts['body']}")
        for name in fonts['files']:console.print(name)
    elif args.action=='add':console.print(str(add_font(args.path,args.name,force=args.force,root=root)))
    elif args.action=='set':console.print(str(set_font(args.role,args.name,args.style,root=root)))
    else:
        data=ensure_data(config);folder=data/'cache/glyph_test'/uuid4().hex
        try:
            manifest=build_demo(folder,config,root,1)
            manifest['width']=1600;manifest['height']=900;manifest['duration_frames']=30;manifest['words']=[];manifest['glyph_test']=True
            manifest['scenes']=manifest['scenes'][:1];manifest['scenes'][0].update(start_f=0,end_f=30,out_overlap_f=0,text_stack=[])
            if args.font:
                path=resolve_font('heading',{'fonts':{'heading':args.font}},root=root)
                shutil.copyfile(path,folder/'public/fonts'/path.name)
                manifest['fonts']['heading']='fonts/'+path.name;manifest['style']['fonts']=manifest['fonts']
            manifest_path=folder/'render_manifest.json';atomic_text(manifest_path,json.dumps(manifest,indent=2))
            out=data/'previews/glyph_test.png';run=render_still(manifest_path,folder/'public',out,0,1,config=config,root=root,report=console.print)
            console.print(f'{out} | {run.seconds:.3f} seconds | GL {run.gl}')
        finally:shutil.rmtree(folder,ignore_errors=True)
    return 0
