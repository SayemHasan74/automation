import type {ReactNode} from 'react';
import {useCurrentFrame} from 'remotion';
import type {Manifest} from '../types';
import {chunkWords,activePhrase} from './captionChunks';import {useCssFont} from './fontCache';import {captionAnchorY} from './textLayout';
export function CaptionFlat({manifest}:{manifest:Manifest}):ReactNode{
 const frame=useCurrentFrame(),cfg=manifest.style.captions;const family=useCssFont(manifest.fonts[cfg.font]);const phrase=activePhrase(chunkWords(manifest.words,cfg.max_words_on_screen,80),frame);if(!phrase)return null;
 const scene=manifest.scenes.find(s=>s.id===phrase.words[0].scene_id),y=captionAnchorY(cfg.position,scene?.layout??'full_image');
 return <div style={{position:'absolute',left:'6%',width:'88%',top:`${(1-y)/2*100}%`,transform:'translateY(-50%)',fontFamily:family,fontSize:manifest.height*0.072,fontWeight:'normal',textAlign:'center',lineHeight:1.12,display:'flex',justifyContent:'center',flexWrap:'wrap',gap:'0.22em',textShadow:'2px 3px 5px black'}}>{phrase.words.map((w,i)=>{const current=frame>=w.start_f&&frame<w.end_f;return <span key={i} style={{visibility:frame<w.start_f?'hidden':'visible',color:w.emphasis||current&&cfg.highlight_current_word?manifest.style.colors.accent:manifest.style.colors.primary,transform:`scale(${w.emphasis?1.15:current&&cfg.highlight_current_word?1.10:1})`}}>{w.word}</span>;})}</div>;
}
