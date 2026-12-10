import type {ReactNode} from 'react';
import {useImage,useTexture,useGeometry} from './textures';
export function Plane({path,depthPath=null,sceneId,aspect,margin,z=0,strength=0,segments=[1,1],transparent=false,opacity=1,offset=[0,0],order=0}:{path:string;depthPath?:string|null;sceneId:string;aspect:number;margin:number;z?:number;strength?:number;segments?:[number,number];transparent?:boolean;opacity?:number;offset?:[number,number];order?:number}):ReactNode{
 const image=useImage(path,sceneId),depth=useImage(depthPath,sceneId);const texture=useTexture(image,aspect);const geometry=useGeometry(aspect,margin,segments,depth,strength);
 if(!texture||depthPath&&!depth)return null;
 return <mesh geometry={geometry} position={[offset[0],offset[1],z]} renderOrder={order}><meshBasicMaterial map={texture} toneMapped={false} transparent={transparent} depthWrite={!transparent} depthTest={!transparent} opacity={opacity}/></mesh>;
}
