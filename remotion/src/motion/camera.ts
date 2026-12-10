import {PerspectiveCamera,Quaternion,Vector3} from 'three';
import {assertNever,type Move,type Focus} from '../vocab';
import {clamp01,easeInOutCubic} from './easing';
import {Z} from './zmap';
export type Vec3=[number,number,number];
export type Pose={position:Vec3;lookAt:Vec3;roll:number};
export const cameraMoveRegistry={push_in:cameraAt,pull_out:cameraAt,orbit:cameraAt,parallax_drift:cameraAt,static:cameraAt};
export const cameraFocusRegistry={center:focusTarget,left:focusTarget,right:focusTarget,top:focusTarget,bottom:focusTarget,subject:focusTarget};
export function focusTarget(focus:Focus,subject:[number,number],aspect:number):[number,number]{
 const bound=(v:number)=>Math.max(-0.35,Math.min(0.35,v));
 switch(focus){case 'center':return [0,0];case 'left':return [-0.18,0];case 'right':return [0.18,0];case 'top':return [0,0.18];case 'bottom':return [0,-0.18];case 'subject':return [bound((subject[0]-0.5)*2*aspect),bound((0.5-subject[1])*2)];default:return assertNever(focus);}
}
export function cameraAt(move:Move,p:number,intensity:number,focus:Focus,subjectCenter:[number,number],aspect:number,fov:number,sceneNumber=0):Pose{
 const q=easeInOutCubic(p),i=clamp01(intensity),d0=1/Math.tan(fov*Math.PI/360);
 const [fx,fy]=focusTarget(focus,subjectCenter,aspect);const x=fx*i,y=fy*i;
 const lookAt:Vec3=[x,y,0];
 switch(move){
 case 'push_in':return {position:[x*q*0.35,y*q*0.35,d0*(1-0.16*i*q)],lookAt,roll:0};
 case 'pull_out':return {position:[x*(1-q)*0.35,y*(1-q)*0.35,d0*(1-0.14*i*(1-q))],lookAt,roll:0};
 case 'orbit':{const a=(-1+2*q)*6*Math.PI/180*i*(sceneNumber%2?-1:1),e=1.5*Math.PI/180*i*Math.sin(Math.PI*q);return {position:[x+d0*Math.sin(a)*Math.cos(e),y+d0*Math.sin(e),d0*Math.cos(a)*Math.cos(e)],lookAt,roll:0};}
 case 'parallax_drift':return {position:[(-0.06+0.12*q)*i,0.02*i*Math.sin(Math.PI*q),d0],lookAt,roll:0.03*i*(2*q-1)};
 case 'static':return {position:[0,0,d0*(1-0.02*q)],lookAt:[0,0,0],roll:0};
 default:return assertNever(move);
 }
}
export function perspective(pose:Pose,aspect:number,fov:number):PerspectiveCamera{
 const camera=new PerspectiveCamera(fov,aspect,0.01,100);
 camera.position.set(...pose.position);camera.lookAt(...pose.lookAt);
 camera.quaternion.multiply(new Quaternion().setFromAxisAngle(new Vector3(0,0,1),pose.roll));
 camera.updateMatrixWorld(true);camera.updateProjectionMatrix();return camera;
}
export function frustumCorners(pose:Pose,aspect:number,fov:number,z:number):Vec3[]{
 const camera=perspective(pose,aspect,fov);
 return [-1,1].flatMap(x=>[-1,1].map(y=>{const ray=new Vector3(x,y,0.5).unproject(camera).sub(camera.position).normalize();const t=(z-camera.position.z)/ray.z;if(t<=0)throw new Error('Camera frustum does not intersect the scene plane');return camera.position.clone().addScaledVector(ray,t).toArray() as Vec3;}));
}
export const depthPlanes=(strength:number):number[]=>[0,Z.fg,Z.bg,strength/2,-strength/2,Z.bg-strength*0.2,Z.bg+strength*0.2];
export function requiredMargin(move:Move,intensity:number,focus:Focus,aspect:number,fov:number,depthStrength:number,subjectCenter:[number,number]=[0.5,0.5],sceneNumber=0):number{
 let needed=1;
 for(let sample=0;sample<=40;sample++)for(const z of depthPlanes(depthStrength))for(const [x,y] of frustumCorners(cameraAt(move,sample/40,intensity,focus,subjectCenter,aspect,fov,sceneNumber),aspect,fov,z))needed=Math.max(needed,Math.abs(x)/aspect,Math.abs(y));
 return needed*1.001;
}
export function limitCamera(move:Move,intensity:number,focus:Focus,aspect:number,fov:number,depthStrength:number,maxMargin:number,subject:[number,number]=[0.5,0.5],sceneNumber=0):{intensity:number;margin:number;limited:boolean}{
 const margin=(i:number)=>requiredMargin(move,i,focus,aspect,fov,depthStrength,subject,sceneNumber);
 if(margin(intensity)<=maxMargin)return {intensity,margin:margin(intensity),limited:false};
 if(margin(0)>maxMargin)throw new Error(`plane_margin_max ${maxMargin} cannot cover the stationary camera`);
 let lo=0,hi=intensity;for(let step=0;step<12;step++){const mid=(lo+hi)/2;if(margin(mid)<=maxMargin)lo=mid;else hi=mid;}
 return {intensity:lo,margin:margin(lo),limited:true};
}
