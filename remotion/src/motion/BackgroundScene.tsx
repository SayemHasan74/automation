import type {ReactNode,CSSProperties} from 'react';
import {Img,OffthreadVideo,Loop,staticFile} from 'remotion';
import {assertNever} from '../vocab';
import type {SceneProps} from '../types';
import {LoopingVideo} from './LoopingVideo';
import {easeInOutCubic} from './easing';
import {SceneCanvas} from './SceneCanvas';
import {TextSlot3D as TextSlot} from './TextSlot';
export const visualSourceRegistry={key_frame_restyle:BackgroundScene,generated_background:BackgroundScene,map_style:BackgroundScene,ui_style:BackgroundScene,abstract_background:BackgroundScene};
export function BackgroundScene(props:SceneProps):ReactNode{
 const {scene,p}=props;const q=easeInOutCubic(p);let transform='';
 switch(scene.camera.move){case 'push_in':case 'static':transform=`scale(${1+0.12*q})`;break;case 'pull_out':transform=`scale(${1.10-0.10*q})`;break;case 'orbit':case 'parallax_drift':transform=`scale(1.08) translateX(${-2+4*q}%)`;break;default:assertNever(scene.camera.move);}
 const style:CSSProperties={width:'100%',height:'100%',objectFit:'cover',transform};
 return <><div style={{position:'absolute',inset:0,overflow:'hidden'}}>{scene.background_video?<LoopingVideo path={scene.background_video} sceneId={scene.id} fps={props.fps} style={style}/>:<Img src={staticFile(scene.image)} style={style} onError={()=>{throw new Error(`Scene ${scene.id}: missing ${scene.image}`);}}/>}</div><SceneCanvas {...props} fixed children3D={<TextSlot {...props} words={scene.words}/>}/></>;
}
