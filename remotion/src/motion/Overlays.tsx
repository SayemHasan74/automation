import type {ReactNode} from 'react';
import type {Motion} from '../types';
export const Vignette=({strength}:{strength:number}):ReactNode=><div style={{position:'absolute',inset:0,pointerEvents:'none',background:`radial-gradient(ellipse at center, transparent 35%, rgba(0,0,0,${strength}) 100%)`}}/>;
export const LightSweep=({p}:{p:number}):ReactNode=><div style={{position:'absolute',inset:'-50%',pointerEvents:'none',opacity:0.12,mixBlendMode:'screen',background:'linear-gradient(115deg, transparent 38%, rgba(255,255,255,0.7) 50%, transparent 62%)',transform:`translateX(${-70+140*p}%)`}}/>;
export const Overlays=({motion,p}:{motion:Motion;p:number}):ReactNode=><><Vignette strength={motion.vignette}/>{motion.light_sweep?<LightSweep p={p}/>:null}</>;
