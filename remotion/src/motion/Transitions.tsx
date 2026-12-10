import type {CSSProperties,ReactNode} from 'react';
import type {Transition} from '../vocab';
import {assertNever} from '../vocab';
import {clamp01,easeInOutCubic} from './easing';
export const transitionRegistry={cut:transitionStyle,fade:transitionStyle,depth_wipe:transitionStyle,whip:transitionStyle};
export function overlapFrames(requested:number,start:number,previousLength:number,length:number):number{return Math.max(0,Math.min(requested,start,Math.floor(previousLength*0.4),Math.floor(length*0.4)));}
export function transitionStyle(type:Transition,p:number,incoming=true):CSSProperties{
 const q=easeInOutCubic(p);
 switch(type){
 case 'cut':return {};
 case 'fade':return incoming?{opacity:q}:{};
 case 'whip':return {transform:`translateX(${incoming?(1-q)*35:-q*35}%)`,filter:`blur(${incoming?(1-q)*14:q*14}px)`};
 case 'depth_wipe':return incoming?{transform:`scale(${1.18-0.18*q})`,clipPath:q>=1?'none':`polygon(0% 100%, 0% ${100-q*220}%, ${q*220}% 100%)`,maskImage:q>=1?'none':`linear-gradient(45deg, black calc(${q*220}% - 40px), transparent ${q*220}%)`}:{transform:`scale(${1+0.08*q})`};
 default:return assertNever(type);
 }
}
export function Transitions({children,type,frame,overlap,outType,outFrame,outOverlap}:{children:ReactNode;type:Transition;frame:number;overlap:number;outType:Transition;outFrame:number;outOverlap:number}):ReactNode{
 const incoming=overlap?transitionStyle(type,clamp01(frame/overlap)):{};
 const outgoing=outOverlap&&outFrame>=0?transitionStyle(outType,clamp01(outFrame/outOverlap),false):{};
 return <div style={{position:'absolute',inset:0,...outgoing}}><div style={{position:'absolute',inset:0,...incoming}}>{children}</div></div>;
}
