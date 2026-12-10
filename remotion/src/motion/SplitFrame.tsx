import type {ReactNode} from 'react';
import {Img,staticFile,OffthreadVideo} from 'remotion';
import {LoopingVideo} from './LoopingVideo';
import type {Style} from '../types';
export function SplitFrame({style,children,width,height,fps}:{style:Style;children:(size:{width:number;height:number})=>ReactNode;width:number;height:number;fps:number}):ReactNode{
 const split=style.motion.split;const size={width:Math.round(width*(1-2*split.margin_pct/100)),height:Math.round(height*split.height_pct/100)};
 const active=style.background?.active;const backdrop={position:'absolute' as const,inset:0,width:'100%',height:'100%',objectFit:'cover' as const};
 return <div style={{position:'absolute',inset:0,background:`linear-gradient(140deg, color-mix(in srgb, ${style.colors.primary} 30%, ${style.colors.shadow}), ${style.colors.shadow})`}}>{active?(/\.(mp4|mov|webm)$/i.test(active)?<LoopingVideo path={active} sceneId="split backdrop" fps={fps} style={backdrop}/>:<Img src={staticFile(active)} style={backdrop}/>):null}<div style={{position:'absolute',left:`${split.margin_pct}%`,top:`${split.top_pct}%`,width:size.width,height:size.height,borderRadius:split.radius_px,boxShadow:'0 20px 60px rgba(0,0,0,0.55)',overflow:'hidden'}}>{children(size)}</div></div>;
}
