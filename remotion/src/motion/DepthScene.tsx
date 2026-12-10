import type {ReactNode} from 'react';
import type {SceneProps} from '../types';
import {SceneCanvas} from './SceneCanvas';
import {Plane} from './Plane';
import {TextSlot3D as TextSlot} from './TextSlot';
import {Z} from './zmap';
export const DepthScene=(props:SceneProps):ReactNode=><SceneCanvas {...props} children3D={<TextSlot {...props} words={props.scene.words} compositionFrame={props.compositionFrame}/>}>{(margin,intensity)=>(<Plane path={props.scene.image} depthPath={props.scene.depth} sceneId={props.scene.id} aspect={props.size.width/props.size.height} margin={margin} segments={props.style.motion.depth_segments??[96,170]} strength={props.style.motion.depth_strength*(0.5+0.5*intensity)}/>)}</SceneCanvas>;
