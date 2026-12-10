import type {ReactNode} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useCurrentFrame} from 'remotion';
import type {Manifest} from '../types';
import {useFont} from './fontCache';import {cachedGeometry} from './geometry';import {chunkWords,activePhrase} from './captionChunks';import {captionAnchorY,layoutCaptionLines,visibleWidth} from './textLayout';import {TextLighting} from './TextLighting';import {Text3D} from './Text3D';import {easeOutBack,easeOutCubic,clamp01} from '../motion/easing';
export function CaptionLayer3D({manifest}:{manifest:Manifest}):ReactNode{
 const frame=useCurrentFrame(),cfg=manifest.style.captions;const font=useFont(manifest.fonts[cfg.font]);if(!font)return null;
 const phrase=activePhrase(chunkWords(manifest.words,cfg.max_words_on_screen,80),frame);if(!phrase)return null;
 const aspect=manifest.width/manifest.height,maxWidth=0.88*visibleWidth(0.3,aspect,manifest.style.motion.fov);
 let height=0.17;let widths=phrase.words.map(w=>cachedGeometry(font.path,font.font,w.word,1,0,0).width*height*(w.emphasis?1.15:1.10)+height*0.22);
 let positions=layoutCaptionLines(phrase.words,widths,maxWidth);
 while((Math.max(...positions.map(p=>p.line))>1||Math.max(...widths)>maxWidth)&&height>0.025){height*=0.9;widths=phrase.words.map(w=>cachedGeometry(font.path,font.font,w.word,1,0,0).width*height*(w.emphasis?1.15:1.10)+height*0.22);positions=layoutCaptionLines(phrase.words,widths,maxWidth);}
 const scene=manifest.scenes.find(s=>s.id===phrase.words[0].scene_id);const anchor=captionAnchorY(cfg.position,scene?.layout??'full_image');
 return <ThreeCanvas width={manifest.width} height={manifest.height} camera={{fov:manifest.style.motion.fov,position:[0,0,1/Math.tan(manifest.style.motion.fov*Math.PI/360)]}} gl={{alpha:true,antialias:true}}><TextLighting/>{phrase.words.map((word,index)=>{const p=positions[index],t=clamp01((frame-word.start_f)/6),current=frame>=word.start_f&&frame<word.end_f;const grow=word.emphasis?1.15:current&&cfg.highlight_current_word?1.10:1;
 return frame<word.start_f?null:<Text3D key={index} text={word.word} role="headline" font={font} color={word.emphasis||current&&cfg.highlight_current_word?manifest.style.colors.accent:manifest.style.colors.primary} fontHeight={height} depthRatio={manifest.style.text3d.depth*(word.emphasis?1.5:1)} bevelRatio={manifest.style.text3d.bevel} shadowStrength={manifest.style.text3d.shadow_strength} position={[p.x,anchor+p.y,0.3]} enter="fade" exit="fade" frameInfo={{frame,appear_f:word.start_f,exit_start_f:phrase.end_f,enter_frames:6,exit_frames:0,side_darken:manifest.style.text3d.side_darken,transform:{dx:0,dy:0,dz:0.5*(1-easeOutCubic(t)),rotX:-35*Math.PI/180*(1-easeOutCubic(t)),rotY:0,scale:(0.6+0.4*easeOutBack(t))*grow,opacity:t}}}/>;})}</ThreeCanvas>;
}
