import {useLayoutEffect,useMemo,type ReactNode} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {PerspectiveCamera,NoToneMapping,SRGBColorSpace} from 'three';
import {cameraAt,limitCamera,perspective} from './camera';
import type {SceneProps} from '../types';
export {frustumCorners} from './camera';
function CameraDriver({pose,aspect,fov}:{pose:ReturnType<typeof cameraAt>;aspect:number;fov:number}):null{
 const camera=useThree(s=>s.camera);
 useLayoutEffect(()=>{const next=perspective(pose,aspect,fov);camera.position.copy(next.position);camera.quaternion.copy(next.quaternion);if(camera instanceof PerspectiveCamera){camera.fov=fov;camera.aspect=aspect;camera.updateProjectionMatrix();}camera.updateMatrixWorld(true);},[camera,pose,aspect,fov]);return null;
}
export function SceneCanvas({scene,style,size,p,index,children3D,children,fixed=false}:{fixed?:boolean;children3D?:ReactNode;children?:(margin:number,intensity:number)=>ReactNode}&SceneProps):ReactNode{
 const aspect=size.width/size.height,motion=style.motion;
 const limited=useMemo(()=>fixed?{intensity:0,margin:1,limited:false}:limitCamera(scene.camera.move,scene.camera.intensity,scene.camera.focus,aspect,motion.fov,motion.depth_strength,motion.plane_margin_max,scene.camera.subject_center,index+1),[scene,aspect,motion,index,fixed]);
 useMemo(()=>{if(limited.limited)console.error(`[NO-EDGES] scene ${scene.id}: intensity ${scene.camera.intensity.toFixed(3)} -> ${limited.intensity.toFixed(3)}; margin ${limited.margin.toFixed(3)}`);},[limited,scene]);
 const pose=fixed?{position:[0,0,1/Math.tan(motion.fov*Math.PI/360)] as [number,number,number],lookAt:[0,0,0] as [number,number,number],roll:0}:cameraAt(scene.camera.move,p,limited.intensity,scene.camera.focus,scene.camera.subject_center,aspect,motion.fov,index);
 return <ThreeCanvas width={size.width} height={size.height} camera={{fov:motion.fov,position:[0,0,1/Math.tan(motion.fov*Math.PI/360)]}} gl={{alpha:true,antialias:true}} onCreated={({gl})=>{gl.toneMapping=NoToneMapping;gl.outputColorSpace=SRGBColorSpace;}}><CameraDriver pose={pose} aspect={aspect} fov={motion.fov}/>{children?.(limited.margin,limited.intensity)}{children3D}</ThreeCanvas>;
}
