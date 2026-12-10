"""Deterministic synthetic assets demonstrate every camera, transition and layout."""
import json
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image,ImageDraw
from guideforge.core.hashing import load_style
from guideforge.motion_vocab import load_vocab
from guideforge.config import Config,merge
from guideforge.platform_utils import atomic_text
from guideforge.render_assets import motion_defaults,shadow_image
from guideforge.render_manifest import cap_overlap,validate_manifest


def build_demo(folder: Path,config: Config,root: Path,scene_seconds: float = 2.5) -> dict[str,Any]:
    if scene_seconds<=0:raise ValueError('scene-seconds must be positive')
    folder.mkdir(parents=True,exist_ok=True);public=folder/'public';public.mkdir(exist_ok=True)
    style,_=load_style(root/'style',config.style.active);visual=style['visual.json']
    motion=merge(motion_defaults(),visual.get('motion',{}));motion['depth_segments']=list(config.render.depth_segments)
    vocab=load_vocab(root);fps=config.video.fps;length=max(3,round(scene_seconds*fps));scenes=[]
    for index,(move,layout) in enumerate((move,layout) for move in vocab['camera_moves'] for layout in ['full_image','split']):
        identifier=f'{move}_{layout}';target=public/'scenes'/identifier;target.mkdir(parents=True,exist_ok=True)
        width,height=540,960;x=np.linspace(0,1,width)[None,:];y=np.linspace(0,1,height)[:,None]
        pixels=np.empty((height,width,3),dtype=np.uint8)
        pixels[:,:,0]=(40+180*x+20*y)%256;pixels[:,:,1]=np.clip(35+160*y+index*6,0,255);pixels[:,:,2]=(200-120*x+30*y)%256
        bg=Image.fromarray(pixels);bg.save(target/'bg.png')
        fg=Image.new('RGBA',(width,height),(0,0,0,0));draw=ImageDraw.Draw(fg);draw.rounded_rectangle((150,260,390,680),radius=65,fill=(255,190,55,255));draw.ellipse((190,300,310,420),fill=(255,245,220,255));fg.save(target/'fg.png')
        image=bg.convert('RGBA');image.alpha_composite(fg);image.convert('RGB').save(target/'image.png')
        depth=np.tile(np.linspace(30,140,height,dtype=np.uint8)[:,None],(1,width));depth[260:680,150:390]=240;Image.fromarray(depth).save(target/'depth.png')
        shadow_image(target/'fg.png',target/'shadow.png',motion['shadow']['blur_px'])
        transition='cut' if index==0 else vocab['transitions'][(index-1)%len(vocab['transitions'])]
        requested=int(visual.get('transitions',{}).get('duration_frames',12)) if transition!='cut' else 0
        overlap=cap_overlap(requested,index*length,length,length)
        if scenes:scenes[-1]['out_overlap_f']=overlap
        rel=lambda name:(target/name).relative_to(public).as_posix()
        layered=index%3==0;deep=index%3==1
        scenes.append({'id':identifier,'start_f':index*length,'end_f':(index+1)*length,'in_overlap_f':overlap,'out_overlap_f':0,'kind':'generated','layout':layout,'depth_hint':'foreground_subject' if layered else 'landscape' if deep else 'flat','image':rel('image.png'),'depth':rel('depth.png') if layered or deep else None,'fg':rel('fg.png') if layered else None,'bg':rel('bg.png') if layered else None,'shadow':rel('shadow.png') if layered else None,'background_video':None,'camera':{'move':move,'intensity':0.8,'focus':'center','subject_center':[0.5,0.5]},'transition_in':{'type':transition,'frames':overlap},'text_stack':[],'words':[],'beat_ids':[]})
    manifest={'job_id':'motion_demo','fps':fps,'width':config.video.vertical.width,'height':config.video.vertical.height,'duration_frames':length*len(scenes),'format':'vertical','style':{key:visual.get(key,{}) for key in ['colors','fonts','captions','text3d','camera','transitions']},'scenes':scenes};manifest['style']['motion']=motion
    from guideforge.fonts import copy_fonts
    from guideforge.text_schedule import text_defaults,caption_defaults,schedule_text_items
    manifest['fonts']=copy_fonts(visual,public,root=root)
    manifest['style']['fonts']=manifest['fonts']
    manifest['style']['captions']=merge(caption_defaults(),visual.get('captions',{}))
    manifest['style']['text3d']=merge(text_defaults(),visual.get('text3d',{}))
    sample='Explore this vivid world with smooth camera motion. Stack bold words in depth, then place text behind the subject. Follow each caption as the next word pops into view.'
    tokens=sample.split();manifest['words']=[]
    for i,word in enumerate(tokens):
        start=round(i*manifest['duration_frames']/len(tokens));end=max(start+1,round((i+1)*manifest['duration_frames']/len(tokens))-2)
        scene=next(s for s in scenes if s['start_f']<=start<s['end_f'])
        manifest['words'].append({'word':word,'start_f':start,'end_f':end,'emphasis':i==12,'scene_id':scene['id'],'beat_id':scene['id']})
    enters=vocab['text_enter'];exits=vocab['text_exit']
    for i,scene in enumerate(scenes):
        scene['text_stack']=[{'text':'MOTION' if i%2==0 else 'DEPTH','role':'headline','emphasis':False,'depth_layer':0,'enter':enters[i%len(enters)],'exit':exits[i%len(exits)]},{'text':'BEHIND SUBJECT' if i==0 else 'STACKED WORDS','role':'keyword','emphasis':False,'depth_layer':2 if i==0 else 1,'enter':enters[(i+1)%len(enters)],'exit':exits[(i+1)%len(exits)]},{'text':'3D','role':'number','emphasis':True,'depth_layer':3,'enter':enters[(i+2)%len(enters)],'exit':exits[(i+2)%len(exits)]}]
        scene['words']=[word for word in manifest['words'] if word['scene_id']==scene['id']]
        scene['text_stack']=schedule_text_items(scene,manifest['words'],fps,manifest['style']['text3d']['enter_frames'],manifest['style']['text3d']['exit_frames'])
    validate_manifest(manifest);atomic_text(folder/'render_manifest.json',json.dumps(manifest,indent=2));return manifest
