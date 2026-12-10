import {useEffect,useState,type CSSProperties,type ReactNode} from 'react';
import {cancelRender,continueRender,delayRender,Loop,OffthreadVideo,staticFile} from 'remotion';
import {getVideoMetadata} from '@remotion/media-utils';
export function LoopingVideo({path,sceneId,fps,style}:{path:string;sceneId:string;fps:number;style:CSSProperties}):ReactNode{
 const [frames,setFrames]=useState<number|null>(null);
 const [handle]=useState(()=>delayRender(`Scene ${sceneId}: metadata ${path}`));
 useEffect(()=>{let active=true;getVideoMetadata(staticFile(path)).then(meta=>{if(active){setFrames(Math.max(1,Math.ceil(meta.durationInSeconds*fps)));continueRender(handle);}}).catch(()=>cancelRender(new Error(`Scene ${sceneId}: missing video ${path}`)));return()=>{active=false;continueRender(handle);};},[path,sceneId,fps,handle]);
 return frames?<Loop durationInFrames={frames}><OffthreadVideo src={staticFile(path)} muted style={style} onError={()=>{throw new Error(`Scene ${sceneId}: missing ${path}`);}}/></Loop>:null;
}
