import {useMemo,type ReactNode} from 'react';
import {Color} from 'three';
import type {LoadedFont} from './fontCache';
import {cachedGeometry} from './geometry';
import {textEnter,textExit,type Enter,type Exit,type TextTransform} from './textMotion';
import type {Role} from './textLayout';
export type FrameInfo={frame:number;appear_f:number;exit_start_f:number;enter_frames:number;exit_frames:number;emphasis?:boolean;side_darken?:number;rotation_y?:number;transform?:TextTransform};
export type Text3DProps={text:string;role:Role;font:LoadedFont;color:string;sideColor?:string;fontHeight:number;depthRatio:number;bevelRatio:number;shadowStrength:number;position:[number,number,number];enter:Enter;exit:Exit;frameInfo:FrameInfo;renderOrder?:number};
export function Text3D(props:Text3DProps):ReactNode{
 const {text,font,fontHeight,frameInfo:f}=props;
 const geometry=useMemo(()=>cachedGeometry(font.path,font.font,text,fontHeight,props.role==='subtitle'?0:props.depthRatio*(f.emphasis?1.5:1),props.role==='subtitle'?0:props.bevelRatio).geometry,[font,text,fontHeight,props.depthRatio,props.bevelRatio,props.role,f.emphasis]);
 let motion=f.transform??(f.frame<f.appear_f+f.enter_frames?textEnter(props.enter,(f.frame-f.appear_f)/Math.max(1,f.enter_frames)):f.frame>=f.exit_start_f?textExit(props.exit,(f.frame-f.exit_start_f)/Math.max(1,f.exit_frames)):textEnter('fade',1));
 if(f.frame<f.appear_f||motion.opacity<=0||motion.scale<=0)return null;
 const pulse=f.emphasis&&f.frame>=f.appear_f+f.enter_frames&&f.frame<f.appear_f+f.enter_frames+12?1+0.06*Math.sin(Math.PI*(f.frame-f.appear_f-f.enter_frames)/12):1;
 const side=props.sideColor??new Color(props.color).multiplyScalar(1-(f.side_darken??0.45)).getStyle();
 return <group position={[props.position[0]+motion.dx,props.position[1]+motion.dy,props.position[2]+motion.dz]} rotation={[motion.rotX,motion.rotY+(f.rotation_y??0),0]} scale={motion.scale*pulse}>
 {[1.01,1.03,1.06].map((scale,i)=><mesh key={scale} geometry={geometry} position={[0.03,-0.045,-0.03-i*0.001]} scale={[scale,scale,0.001]} renderOrder={props.renderOrder??4}><meshBasicMaterial color="black" transparent depthWrite={false} opacity={[0.5,0.3,0.15][i]*props.shadowStrength*motion.opacity}/></mesh>)}
 <mesh geometry={geometry} renderOrder={props.renderOrder??4}><meshStandardMaterial attach="material-0" color={props.color} roughness={0.55} metalness={0.05} opacity={motion.opacity} transparent={true} depthWrite={motion.opacity>=1}/><meshStandardMaterial attach="material-1" color={side} roughness={0.7} opacity={motion.opacity} transparent={true} depthWrite={motion.opacity>=1}/></mesh></group>;
}
