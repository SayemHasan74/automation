import type {ReactNode} from 'react';
import {Img,OffthreadVideo,interpolate,spring,staticFile,useCurrentFrame} from 'remotion';
import type {Manifest,SceneProps,GuidePresentation,Guide} from '../types';
import {useCssFont} from '../text/fontCache';
import {activePhrase,chunkWords} from '../text/captionChunks';
const clamp={extrapolateLeft:'clamp',extrapolateRight:'clamp'} as const;

function depthShadow(p:GuidePresentation,scale:number):string {
 return [...p.extrusion_colors.map((color,i)=>`${(i+1)*p.extrusion_step_px*scale}px ${(i+1)*p.extrusion_step_px*scale}px 0 ${color}`),`${p.shadow_offset_px[0]*scale}px ${p.shadow_offset_px[1]*scale}px ${p.shadow_blur_px*scale}px ${p.shadow_color}`].join(',');
}

export function GuideEditorial(props:SceneProps):ReactNode {
 const {scene,style,size,fps,index}=props,guide=style.guide!,p=guide.presentation!;
 const heading=useCssFont(style.fonts.heading),body=useCssFont(style.fonts.body);
 const local=useCurrentFrame(),frame=(props.compositionFrame??local)-scene.start_f;
 const scale=size.height/p.base_height,rate=fps/p.base_fps;
 const length=scene.end_f-scene.start_f,progress=Math.max(0,Math.min(1,frame/Math.max(1,length)));
 const card=scene.guide_card;
 const labels=(card?.headline_lines??scene.text_stack.map(item=>item.text)).slice(0,3);
 const maps=scene.map_images??[],images=maps.length?maps:[scene.image];
 const imageIndex=Math.min(images.length-1,Math.floor(progress*images.length));
 const imageIn=maps.length&&!p.animate_maps?1:spring({frame:frame-p.image_enter_delay_frames*rate,fps,config:{damping:p.image_damping,stiffness:p.image_stiffness}});
 const backdropScale=interpolate(frame,[0,length],p.background_scale,clamp);
 const textShadow=depthShadow(p,scale);
 return <div style={{position:'absolute',inset:0,overflow:'hidden',background:style.colors.shadow,color:style.colors.primary,perspective:p.perspective_px*scale}}>
  {style.background?.active?<Img src={staticFile(style.background.active)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover',transform:`scale(${backdropScale})`}}/>:null}
  <div style={{position:'absolute',inset:0,background:p.background_overlay}}/>
  <div style={{position:'absolute',top:`${p.header_top_pct}%`,left:`${p.header_margin_pct}%`,right:`${p.header_margin_pct}%`,display:'flex',justifyContent:'space-between',gap:12*scale,fontFamily:body,fontSize:p.header_font_px*scale,fontWeight:p.body_font_weight,letterSpacing:p.header_tracking_px*scale,color:p.label_color}}>
   <span>{p.header_text}</span><span style={{maxWidth:'48%',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{p.game_label||guide.game_label||''}</span>
  </div>
  <div style={{position:'absolute',top:`${p.tag_top_pct}%`,left:`${p.header_margin_pct}%`,right:`${p.header_margin_pct}%`,fontFamily:body,fontSize:p.header_font_px*scale,fontWeight:p.body_font_weight,letterSpacing:p.tag_tracking_px*scale,color:p.label_color,textTransform:'uppercase',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{card?.tag??''}</div>
  <div style={{position:'absolute',top:`${guide.headline_top_pct}%`,height:`${guide.headline_height_pct}%`,left:0,right:0,overflow:'hidden'}}>
   {labels.map((label,row)=>{
    const text=label.toUpperCase();const base=text.length>p.long_word_chars?p.long_font_px[row]:p.headline_font_px[row];
    const available=size.width*(1-p.headline_left_pct[row]/100-p.header_margin_pct/100);
    const fontSize=Math.min(base*scale,available/Math.max(1,text.length*p.character_width_ratio));
    return <div key={row} style={{position:'absolute',top:p.headline_y_px[row]*scale,left:`${p.headline_left_pct[row]}%`,whiteSpace:'nowrap',display:'flex',fontFamily:heading,fontWeight:400,fontSize,lineHeight:p.headline_line_height,letterSpacing:p.headline_tracking_px*scale,color:p.headline_colors[row],textShadow,transform:`rotateZ(${p.headline_rotate_deg[row]}deg)`}}>
     {Array.from(text).map((letter,n)=>{
      const enter=spring({frame:frame-(row*p.row_delay_frames+n*p.letter_delay_frames)*rate,fps,config:{damping:p.letter_damping+(n%3),stiffness:p.letter_stiffness,mass:p.letter_mass}});
      const vector=p.letter_vectors[(n+row*2+index)%p.letter_vectors.length];
      return <span key={n} style={{display:'inline-block',whiteSpace:'pre',opacity:Math.max(0,Math.min(1,enter*2)),transform:`perspective(${p.perspective_px*scale}px) translate3d(${(1-enter)*vector[0]*scale}px,${(1-enter)*vector[1]*scale}px,${(1-enter)*p.letter_start_z_px*scale}px) rotateX(${(1-enter)*vector[2]}deg) rotateY(${(1-enter)*vector[3]}deg) rotateZ(${(1-enter)*vector[4]}deg) scale(${p.letter_start_scale+(1-p.letter_start_scale)*enter})`}}>{letter}</span>;
     })}
    </div>;
   })}
  </div>
  <div style={{position:'absolute',top:`${guide.frame_top_pct}%`,height:`${guide.frame_height_pct}%`,left:`${guide.frame_margin_pct}%`,right:`${guide.frame_margin_pct}%`,borderRadius:p.frame_radius_px*scale,overflow:'hidden',border:`${p.frame_border_px*scale}px solid ${p.frame_border_color}`,boxShadow:`0 ${p.frame_shadow_y_px*scale}px ${p.frame_shadow_blur_px*scale}px ${p.shadow_color}`,background:p.frame_background,transform:`perspective(${p.perspective_px*scale}px) translate3d(${(1-imageIn)*(index%2?1:-1)*p.image_enter_x_px*scale}px,${(1-imageIn)*p.image_enter_y_px*scale}px,${(1-imageIn)*p.image_enter_z_px*scale}px) rotateY(${(1-imageIn)*(index%2?-1:1)*p.image_enter_rotate_y_deg}deg)`,opacity:Math.max(0,Math.min(1,imageIn*2))}}>
   {scene.map_video&&guide.map_mode!=='discrete'?<><OffthreadVideo src={staticFile(scene.map_video)} muted style={{width:'100%',height:'100%',objectFit:'contain'}}/>{maps.length&&frame>=length-Math.min(length*.5,(guide.map_final_hold_seconds??1.5)*fps)?<Img src={staticFile(maps[maps.length-1])} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>:null}</>:maps.length?<MapViews images={maps} frame={frame} length={length} fps={fps} guide={guide}/>:<Img key={images[imageIndex]} src={staticFile(images[imageIndex])} style={{width:'100%',height:'100%',objectFit:scene.image_fit??p.frame_fit,objectPosition:`${p.frame_focus_pct[0]}% ${p.frame_focus_pct[1]}%`}}/>}
  </div>
  {card?.stamp?<div style={{position:'absolute',top:`${p.stamp_top_pct}%`,right:`${p.stamp_right_pct}%`,maxWidth:`${p.stamp_max_width_pct}%`,background:p.stamp_background,color:p.stamp_color,padding:`${p.stamp_padding_px[0]*scale}px ${p.stamp_padding_px[1]*scale}px`,fontFamily:body,fontWeight:p.body_font_weight,fontSize:p.stamp_font_px*scale,letterSpacing:p.stamp_tracking_px*scale,textTransform:'uppercase',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis',transform:`rotate(${p.stamp_rotate_deg}deg)`,boxShadow:`${p.stamp_shadow_px[0]*scale}px ${p.stamp_shadow_px[1]*scale}px 0 ${p.stamp_shadow_color}`}}>{card.stamp}</div>:null}
 </div>;
}

export function EditorialCaptions({manifest}:{manifest:Manifest}):ReactNode {
 const frame=useCurrentFrame(),guide=manifest.style.guide!,p=guide.presentation!,cfg=manifest.style.captions;
 const body=useCssFont(manifest.fonts.body),scale=manifest.height/p.base_height;
 const phrase=activePhrase(chunkWords(manifest.words,cfg.max_words_on_screen,p.caption_max_chars),frame);
 if(!phrase||cfg.style==='off')return null;
 return <div style={{position:'absolute',top:`${guide.caption_top_pct}%`,height:`${guide.caption_height_pct}%`,left:`${p.header_margin_pct}%`,right:`${p.header_margin_pct}%`,display:'flex',justifyContent:'center',alignItems:'flex-start',fontFamily:body,fontWeight:p.body_font_weight,fontSize:p.caption_font_px*scale,lineHeight:p.caption_line_height,textAlign:'center',textShadow:`0 ${p.caption_shadow_y_px*scale}px ${p.caption_shadow_blur_px*scale}px ${p.shadow_color}`,overflow:'hidden'}}>
  <span>{phrase.words.map((word,i)=>{const current=frame>=word.start_f&&frame<word.end_f;return <span key={i} style={{display:'inline-block',whiteSpace:'pre',margin:`0 ${p.caption_word_gap_px*scale}px`,color:current&&cfg.highlight_current_word?p.caption_active_color:p.caption_color,transform:`scale(${current?p.caption_active_scale:1})`}}>{word.word}</span>;})}</span>
 </div>;
}


export function MapViews({images,frame,length,fps,guide}:{images:string[];frame:number;length:number;fps:number;guide:Guide}):ReactNode {
 const smooth=guide.map_mode==='auto';
 const hold=Math.min(length*.5,(guide.map_final_hold_seconds??1.5)*fps);
 const per=images.length>1?(length-hold)/(images.length-1):length;
 const index=Math.min(images.length-1,Math.max(0,Math.floor(frame/Math.max(1,per))));
 const local=frame-index*per,transition=Math.min(per*.25,guide.map_transition_frames??8);
 const blend=smooth&&index<images.length-1?interpolate(local,[per-transition,per],[0,1],clamp):0;
 const zoom=smooth?interpolate(local,[0,per],[guide.map_zoom_scale?.[0]??1,guide.map_zoom_scale?.[1]??1],clamp):1;
 const style={position:'absolute' as const,inset:0,width:'100%',height:'100%',objectFit:'contain' as const};
 return <div style={{position:'absolute',inset:0}}>
  <Img src={staticFile(images[index])} style={{...style,transform:`scale(${zoom})`}}/>
  {blend>0?<Img src={staticFile(images[index+1])} style={{...style,opacity:blend,transform:`scale(${guide.map_zoom_scale?.[0]??1})`}}/>:null}
 </div>;
}
