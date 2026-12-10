import {useEffect,useLayoutEffect,useMemo,useState,createContext,useContext} from 'react';
import {cancelRender,continueRender,delayRender,staticFile} from 'remotion';
import {PlaneGeometry,SRGBColorSpace,Texture,LinearFilter} from 'three';
export const ImageAssetsContext=createContext<Record<string,HTMLImageElement>>({});
export function useImage(path:string|null,sceneId:string):HTMLImageElement|null{
 const assets=useContext(ImageAssetsContext);const ready=path?assets[path]:null;
 const [image,setImage]=useState<HTMLImageElement|null>(ready??null);
 const [handle]=useState(()=>path&&!ready?delayRender(`Scene ${sceneId}: loading ${path}`):null);
 useEffect(()=>{if(!path||ready)return;let active=true;const img=new Image();img.crossOrigin='anonymous';img.onload=()=>{if(active)setImage(img);};img.onerror=()=>{if(active)cancelRender(new Error(`Scene ${sceneId}: missing or unreadable ${path}`));};img.src=staticFile(path);return()=>{active=false;if(handle!==null)continueRender(handle);};},[path,sceneId,handle,ready]);
 useLayoutEffect(()=>{if(image&&handle!==null)continueRender(handle);},[image,handle]);
 return ready??image;
}
export function coverUV(image:HTMLImageElement,aspect:number):{x:number;y:number;ox:number;oy:number}{
 const ratio=image.width/image.height;const x=ratio>aspect?aspect/ratio:1,y=ratio<aspect?ratio/aspect:1;
 return {x,y,ox:(1-x)/2,oy:(1-y)/2};
}
export function useTexture(image:HTMLImageElement|null,aspect:number):Texture|null{
 const texture=useMemo(()=>{if(!image)return null;const t=new Texture(image);t.colorSpace=SRGBColorSpace;t.magFilter=LinearFilter;const uv=coverUV(image,aspect);t.repeat.set(uv.x,uv.y);t.offset.set(uv.ox,uv.oy);t.needsUpdate=true;return t;},[image,aspect]);
 useEffect(()=>()=>texture?.dispose(),[texture]);return texture;
}
export function bilinear(data:Uint8ClampedArray,width:number,height:number,u:number,v:number):number{
 const x=Math.max(0,Math.min(width-1,u*(width-1))),y=Math.max(0,Math.min(height-1,(1-v)*(height-1)));
 const x0=Math.floor(x),y0=Math.floor(y),x1=Math.min(width-1,x0+1),y1=Math.min(height-1,y0+1),a=x-x0,b=y-y0;
 const at=(xx:number,yy:number)=>data[(yy*width+xx)*4]/255;
 return (1-b)*((1-a)*at(x0,y0)+a*at(x1,y0))+b*((1-a)*at(x0,y1)+a*at(x1,y1));
}
export function useGeometry(aspect:number,margin:number,segments:[number,number],depth:HTMLImageElement|null,strength:number):PlaneGeometry{
 const geometry=useMemo(()=>{const geom=new PlaneGeometry(2*aspect*margin,2*margin,...segments);
 if(depth&&strength){const canvas=document.createElement('canvas');canvas.width=depth.width;canvas.height=depth.height;const ctx=canvas.getContext('2d',{willReadFrequently:true});if(!ctx)throw new Error('Cannot read depth pixels');ctx.drawImage(depth,0,0);const pixels=ctx.getImageData(0,0,depth.width,depth.height).data;const uv=coverUV(depth,aspect);const positions=geom.attributes.position;const coords=geom.attributes.uv;for(let index=0;index<positions.count;index++){const d=bilinear(pixels,depth.width,depth.height,coords.getX(index)*uv.x+uv.ox,coords.getY(index)*uv.y+uv.oy);positions.setZ(index,(d-0.5)*strength);}positions.needsUpdate=true;}
 return geom;},[aspect,margin,segments,depth,strength]);
 useEffect(()=>()=>geometry.dispose(),[geometry]);return geometry;
}
