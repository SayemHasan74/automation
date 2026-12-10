import {useEffect,useLayoutEffect,useState} from 'react';
import {delayRender,continueRender,cancelRender,staticFile} from 'remotion';
import * as opentype from 'opentype.js';
export type LoadedFont={font:opentype.Font;path:string};
const resolved=new Map<string,LoadedFont>();
const fonts=new Map<string,Promise<LoadedFont>>();
export function loadFont(path:string):Promise<LoadedFont>{
 if(!fonts.has(path))fonts.set(path,fetch(staticFile(path)).then(response=>{if(!response.ok)throw new Error(`Font missing: ${path}`);return response.arrayBuffer();}).then(buffer=>{const loaded={font:opentype.parse(buffer),path};resolved.set(path,loaded);return loaded;}).catch(error=>{fonts.delete(path);throw error;}));
 return fonts.get(path)!;
}
export function useFont(path:string):LoadedFont|null{
 const [loaded,setLoaded]=useState<LoadedFont|null>(()=>resolved.get(path)??null);const [handle]=useState(()=>delayRender(`Font: ${path}`));
 useEffect(()=>{let active=true;loadFont(path).then(font=>{if(active)setLoaded(font);}).catch(error=>cancelRender(new Error(`Font ${path}: ${String(error)}`)));return()=>{active=false;continueRender(handle);};},[path,handle]);
 useLayoutEffect(()=>{if(loaded)continueRender(handle);},[loaded,handle]);return loaded;
}
const cssFonts=new Map<string,Promise<string>>();
export const cssFontName=(path:string):string=>'GuideForge_'+Array.from(path).map(c=>c.charCodeAt(0).toString(16)).join('');
export function useCssFont(path:string):string{
 const family=cssFontName(path);const [handle]=useState(()=>delayRender(`CSS font ${path}`));
 useEffect(()=>{if(!cssFonts.has(path)){const face=new FontFace(family,`url("${staticFile(path)}")`);cssFonts.set(path,face.load().then(font=>{(document.fonts as FontFaceSet & {add:(face:FontFace)=>void}).add(font);return family;}));}cssFonts.get(path)!.then(()=>continueRender(handle)).catch(error=>cancelRender(new Error(`Font ${path}: ${String(error)}`)));return()=>continueRender(handle);},[path,family,handle]);
 return family;
}
