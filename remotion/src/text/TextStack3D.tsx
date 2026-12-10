import {useMemo,type ReactNode} from 'react';
import {useCurrentFrame} from 'remotion';
import type {TextSlotProps} from '../motion/TextSlot';
import {useFont} from './fontCache';
import {cachedGeometry} from './geometry';
import {fitFontHeight,layoutStack} from './textLayout';
import {Text3D} from './Text3D';import {TextLighting} from './TextLighting';import {Z} from '../motion/zmap';
import {cameraAt,frustumCorners,limitCamera} from '../motion/camera';
export function TextStack3D(props:TextSlotProps):ReactNode{
 const local=useCurrentFrame(),frame=props.compositionFrame??local;const font=useFont(props.style.fonts.heading);
 const settings=props.style.text3d;const aspect=props.size.width/props.size.height;
 const fitted=useMemo(()=>{
  if(!font)return null;
  const m=props.style.motion,scene=props.scene;
  const camera=scene.kind==='background'?{...scene.camera,move:'static' as const,intensity:0,focus:'center' as const}:scene.camera;
  const limited=limitCamera(camera.move,camera.intensity,camera.focus,aspect,m.fov,m.depth_strength,m.plane_margin_max,camera.subject_center);
  const bounds=scene.text_stack.map(item=>{
   let left=-Infinity,right=Infinity,bottom=-Infinity,top=Infinity;
   // Fit the holding text over the full camera path, including its front face.
   const front=cachedGeometry(font.path,font.font,item.text,settings.sizes[item.role],item.role==='subtitle'?0:settings.depth*(item.emphasis?1.5:1),item.role==='subtitle'?0:settings.bevel).geometry.boundingBox!.max.z;
   const z=Z.text[item.depth_layer]+front;
   for(let step=0;step<=40;step++){
    const pose=cameraAt(camera.move,scene.kind==='background'?0:step/40,limited.intensity,camera.focus,camera.subject_center,aspect,m.fov);
    const corners=frustumCorners(pose,aspect,m.fov,z);
    left=Math.max(left,Math.min(...corners.map(p=>p[0])));right=Math.min(right,Math.max(...corners.map(p=>p[0])));
    bottom=Math.max(bottom,Math.min(...corners.map(p=>p[1])));top=Math.min(top,Math.max(...corners.map(p=>p[1])));
   }
   return {left,right,bottom,top};
  });
  const heights=scene.text_stack.map((item,i)=>fitFontHeight(item.role,cachedGeometry(font.path,font.font,item.text,1,0,0).width,0.88*2*Math.max(0.03,Math.min(-bounds[i].left,bounds[i].right)),settings.sizes));
  const actual=scene.text_stack.map((item,i)=>cachedGeometry(font.path,font.font,item.text,heights[i],item.role==='subtitle'?0:settings.depth,item.role==='subtitle'?0:settings.bevel).height);
  const positions=layoutStack(scene.text_stack,actual,settings.stack_overlap,scene.layout,aspect);
  const top=Math.max(...positions.map((p,i)=>p.y+actual[i]*p.scale/2)),bottom=Math.min(...positions.map((p,i)=>p.y-actual[i]*p.scale/2));
  const safeTop=Math.min(0.9,...bounds.map(b=>b.top-0.06*(b.top-b.bottom))),safeBottom=Math.max(-0.9,...bounds.map(b=>b.bottom+0.06*(b.top-b.bottom)));
  const factor=Math.min(1,(safeTop-safeBottom)/Math.max(0.001,top-bottom));const center=(top+bottom)/2,half=(top-bottom)*factor/2;
  const adjusted=Math.max(safeBottom+half,Math.min(safeTop-half,center));
  return {heights,positions:positions.map(p=>({...p,y:(p.y-center)*factor+adjusted,scale:p.scale*factor}))};
 },[font,props.scene,props.style,aspect]);
 if(!font||!fitted)return null;
 return <><TextLighting/>{props.scene.text_stack.map((item,index)=>{const position=fitted.positions[index];const accent=item.emphasis||item.role==='keyword'||item.role==='number';return <Text3D key={index} text={item.text} role={item.role} font={font} color={accent?props.style.colors.accent:props.style.colors.primary} fontHeight={fitted.heights[index]*position.scale} depthRatio={settings.depth} bevelRatio={settings.bevel} shadowStrength={settings.shadow_strength} position={[position.x,position.y,position.z]} enter={item.enter} exit={item.exit} renderOrder={item.depth_layer>=2?1:4} frameInfo={{frame,appear_f:item.appear_f,exit_start_f:item.exit_start_f,enter_frames:settings.enter_frames,exit_frames:settings.exit_frames,emphasis:item.emphasis,side_darken:settings.side_darken}}/>;})}</>;
}
