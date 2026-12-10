import {clamp01,easeOutCubic,easeOutBack,easeInCubic} from '../motion/easing';
export type Enter='fly_in'|'rise'|'drop'|'tilt_in'|'scale_pop'|'fade';
export type Exit='fly_out'|'sink'|'tilt_out'|'scale_out'|'fade';
export type TextTransform={dx:number;dy:number;dz:number;rotX:number;rotY:number;scale:number;opacity:number};
const base=():TextTransform=>({dx:0,dy:0,dz:0,rotX:0,rotY:0,scale:1,opacity:1});
export const textEnterRegistry={fly_in:textEnter,rise:textEnter,drop:textEnter,tilt_in:textEnter,scale_pop:textEnter,fade:textEnter};
export const textExitRegistry={fly_out:textExit,sink:textExit,tilt_out:textExit,scale_out:textExit,fade:textExit};
const never=(value:never):never=>{throw new Error(`Unknown text motion ${String(value)}`);};
export function textEnter(kind:Enter,p:number):TextTransform{
 const t=clamp01(p),q=easeOutCubic(t),value=base();if(t===1)return value;
 switch(kind){case 'fly_in':return {...value,dx:0.15*(1-q),dz:1.4*(1-q),opacity:clamp01(t/0.4)};case 'rise':return {...value,dy:-0.35*(1-q),opacity:t};case 'drop':return {...value,dy:0.45*(1-easeOutBack(t)),opacity:t};case 'tilt_in':return {...value,rotY:-70*Math.PI/180*(1-q),rotX:20*Math.PI/180*(1-q),opacity:t};case 'scale_pop':return {...value,scale:1+3.15*(t-1)**3+2.15*(t-1)**2,opacity:t};case 'fade':return {...value,opacity:t};default:return never(kind);}
}
export function textExit(kind:Exit,p:number):TextTransform{
 const t=clamp01(p),q=easeInCubic(t),value=base();if(t===0)return value;
 switch(kind){case 'fly_out':return {...value,dz:1.4*q,opacity:1-clamp01((t-0.5)*2)};case 'sink':return {...value,dy:-0.35*q,opacity:1-t};case 'tilt_out':return {...value,rotY:70*Math.PI/180*q,opacity:1-t};case 'scale_out':return {...value,scale:1-q,opacity:1-t};case 'fade':return {...value,opacity:1-t};default:return never(kind);}
}
