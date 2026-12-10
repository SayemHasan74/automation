import {spring} from 'remotion';
export const clamp01=(p:number):number=>Math.max(0,Math.min(1,p));
export const easeInCubic=(p:number):number=>clamp01(p)**3;
export const easeOutCubic=(p:number):number=>1-(1-clamp01(p))**3;
export const easeInOutCubic=(p:number):number=>{const t=clamp01(p);return t<0.5?4*t*t*t:1-(-2*t+2)**3/2;};
export const easeOutBack=(p:number):number=>{const t=clamp01(p);return 1+2.70158*(t-1)**3+1.70158*(t-1)**2;};
export const springAt=(frame:number,fps:number):number=>spring({frame,fps,config:{damping:20,stiffness:120,mass:1}});
