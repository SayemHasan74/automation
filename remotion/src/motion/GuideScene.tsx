import {GuideEditorial,EditorialCaptions,MapViews} from './GuideEditorial';
import type {ReactNode} from 'react';
import {Img,OffthreadVideo,staticFile,useCurrentFrame} from 'remotion';
import type {Manifest,SceneProps} from '../types';
import {useCssFont} from '../text/fontCache';
import {activePhrase,chunkWords} from '../text/captionChunks';

// Fixed non-overlapping zones: headline, contained gameplay, caption phrase.
export function GuideScene(props:SceneProps):ReactNode {
 if(props.style.guide?.presentation?.template==='stacked_editorial')return <GuideEditorial {...props}/>;
 return <LegacyGuideScene {...props}/>;
}
function LegacyGuideScene({scene,style,size,compositionFrame,fps}:SceneProps):ReactNode {
 const guide=style.guide!,font=useCssFont(style.fonts.heading);
 const local=useCurrentFrame(),frame=compositionFrame??local;
 const maps=scene.map_images??[];
 const images=maps.length?maps:[scene.image];
 const index=Math.min(images.length-1,Math.max(0,Math.floor((frame-scene.start_f)/Math.max(1,scene.end_f-scene.start_f)*images.length)));
 const headline=scene.text_stack[0]?.text??'';
 return <div style={{position:'absolute',inset:0,background:style.colors.shadow}}>
  {style.background?.active?<Img src={staticFile(style.background.active)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover'}}/>:null}
  <div style={{position:'absolute',top:`${guide.headline_top_pct}%`,height:`${guide.headline_height_pct}%`,left:'6%',width:'88%',display:'flex',alignItems:'center',justifyContent:'center',textAlign:'center',fontFamily:font,fontSize:size.height*.045,lineHeight:1.15,color:style.colors.accent,textShadow:'2px 3px 6px black',overflow:'hidden'}}>{headline}</div>
  <div style={{position:'absolute',left:`${guide.frame_margin_pct}%`,right:`${guide.frame_margin_pct}%`,top:`${guide.frame_top_pct}%`,height:`${guide.frame_height_pct}%`,display:'flex',alignItems:'center',justifyContent:'center'}}>
   {scene.map_video?<><OffthreadVideo src={staticFile(scene.map_video)} muted style={{width:'100%',height:'100%',objectFit:'contain'}}/>{maps.length&&frame-scene.start_f>=scene.end_f-scene.start_f-Math.min((scene.end_f-scene.start_f)*.5,(guide.map_final_hold_seconds??1.5)*fps)?<Img src={staticFile(maps[maps.length-1])} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>:null}</>:maps.length?<MapViews images={maps} frame={frame-scene.start_f} length={scene.end_f-scene.start_f} fps={fps} guide={guide}/>:<Img key={images[index]} src={staticFile(images[index])} style={{maxWidth:'100%',maxHeight:'100%',width:'100%',height:'100%',objectFit:'contain'}}/>}
  </div>
 </div>;
}

export function GuideCaptions({manifest}:{manifest:Manifest}):ReactNode {
 if(manifest.style.guide?.presentation?.template==='stacked_editorial')return <EditorialCaptions manifest={manifest}/>;
 return <LegacyCaptions manifest={manifest}/>;
}
function LegacyCaptions({manifest}:{manifest:Manifest}):ReactNode {
 const frame=useCurrentFrame(),guide=manifest.style.guide!,cfg=manifest.style.captions;
 const font=useCssFont(manifest.fonts[cfg.font]);
 const phrase=activePhrase(chunkWords(manifest.words,cfg.max_words_on_screen,64),frame);
 if(!phrase||cfg.style==='off')return null;
 return <div style={{position:'absolute',top:`${guide.caption_top_pct}%`,height:`${guide.caption_height_pct}%`,left:'6%',width:'88%',display:'flex',alignItems:'center',justifyContent:'center',fontFamily:font,fontSize:manifest.height*.043,lineHeight:1.2,textAlign:'center',color:manifest.style.colors.primary,textShadow:'2px 3px 6px black',overflow:'hidden'}}>
  <span>{phrase.words.map((word,index)=><span key={index} style={{color:cfg.highlight_current_word&&frame>=word.start_f&&frame<word.end_f?manifest.style.colors.accent:manifest.style.colors.primary}}>{index?' ':''}{word.word}</span>)}</span>
 </div>;
}
