import type {ReactNode} from 'react';
import type {SceneProps} from '../types';
import {SceneCanvas} from './SceneCanvas';
import {Plane} from './Plane';
import {TextSlot3D as TextSlot} from './TextSlot';
import {Z} from './zmap';
export const FlatScene=(props:SceneProps):ReactNode=><SceneCanvas {...props} children3D={<TextSlot {...props} words={props.scene.words} compositionFrame={props.compositionFrame}/>}>{(margin,intensity)=>(<Plane path={props.scene.image} sceneId={props.scene.id} aspect={props.size.width/props.size.height} margin={margin}/>)}</SceneCanvas>;
