import type {ReactNode} from 'react';
import type {SceneProps} from '../types';
import {assertNever} from '../vocab';
import {GuideScene} from './GuideScene';
import {SceneAssets} from './SceneAssets';
import {FlatScene} from './FlatScene';import {DepthScene} from './DepthScene';import {LayeredScene} from './LayeredScene';import {BackgroundScene} from './BackgroundScene';import {SplitFrame} from './SplitFrame';import {Overlays} from './Overlays';import {TextSlot2D as TextSlot} from './TextSlot';
export const layoutRegistry={full_image:SceneRenderer,image_with_text_stack:SceneRenderer,text_only:SceneRenderer,split:SplitFrame};
export const depthHintRegistry={flat:FlatScene,ui_panel:FlatScene,landscape:DepthScene,foreground_subject:LayeredScene};
export function SceneRenderer(props:SceneProps):ReactNode{if(props.style.guide?.enabled)return <GuideScene {...props}/>;return <SceneAssets scene={props.scene} style={props.style}><SceneBody {...props}/></SceneAssets>;}
function SceneBody(props:SceneProps):ReactNode{
 const {scene}=props;if(!scene.image)throw new Error(`Scene ${scene.id}: missing image path`);
 const picture=(size:SceneProps['size'])=>{const sized={...props,size};let content:ReactNode;
 switch(scene.depth_hint){case 'flat':case 'ui_panel':case 'landscape':case 'foreground_subject':break;default:assertNever(scene.depth_hint);}
 switch(scene.kind){case 'background':content=<BackgroundScene {...sized}/>;break;case 'restyle':case 'generated':content=scene.fg&&scene.bg?<LayeredScene {...sized}/>:scene.depth?<DepthScene {...sized}/>:<FlatScene {...sized}/>;break;default:content=assertNever(scene.kind);}
 return <>{content}<Overlays motion={props.style.motion} p={props.p}/><div style={{position:'absolute',inset:0,pointerEvents:'none'}}><TextSlot {...sized} words={scene.words} compositionFrame={props.compositionFrame}/></div></>;};
 switch(scene.layout){case 'split':return <SplitFrame style={props.style} width={props.size.width} height={props.size.height} fps={props.fps}>{picture}</SplitFrame>;case 'full_image':case 'image_with_text_stack':case 'text_only':return picture(props.size);default:return assertNever(scene.layout);}
}
