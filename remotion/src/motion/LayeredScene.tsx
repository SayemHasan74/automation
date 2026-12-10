import type {ReactNode} from 'react';
import type {SceneProps} from '../types';
import {SceneCanvas} from './SceneCanvas';
import {Plane} from './Plane';
import {TextSlot3D as TextSlot} from './TextSlot';
import {Z} from './zmap';
export const LayeredScene=(props:SceneProps):ReactNode=><SceneCanvas {...props} children3D={<TextSlot {...props} words={props.scene.words} compositionFrame={props.compositionFrame}/>}>{(margin,intensity)=>(<><Plane path={props.scene.bg!} depthPath={props.scene.depth} sceneId={props.scene.id} aspect={props.size.width/props.size.height} margin={margin} z={Z.bg} segments={props.style.motion.depth_segments??[96,170]} strength={props.style.motion.depth_strength*0.4*(0.5+0.5*intensity)}/>{props.scene.shadow?<Plane path={props.scene.shadow} sceneId={props.scene.id} aspect={props.size.width/props.size.height} margin={margin} z={Z.fg-0.01} transparent opacity={props.style.motion.shadow.opacity} offset={props.style.motion.shadow.offset} order={2}/>:null}<Plane path={props.scene.fg!} sceneId={props.scene.id} aspect={props.size.width/props.size.height} margin={margin} z={Z.fg} transparent order={3}/></>)}</SceneCanvas>;
