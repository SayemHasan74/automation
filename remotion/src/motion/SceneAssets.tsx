import type {ReactNode} from 'react';
import {useFont} from '../text/fontCache';
import type {Scene,Style} from '../types';
import {useImage,ImageAssetsContext} from './textures';
// Mount the canvas only after every large texture is available. A newly loaded
// texture must not arrive after ThreeCanvas has already advanced this frame.
export function SceneAssets({scene,style,children}:{scene:Scene;style:Style;children:ReactNode}):ReactNode{
 const paths=[scene.image,scene.depth,scene.fg,scene.bg,scene.shadow];
 const loaded=[useImage(scene.image,scene.id),useImage(scene.depth,scene.id),useImage(scene.fg,scene.id),useImage(scene.bg,scene.id),useImage(scene.shadow,scene.id)];
 if(paths.some((path,index)=>path&&!loaded[index]))return null;
 const assets:Record<string,HTMLImageElement>={};paths.forEach((path,index)=>{if(path&&loaded[index])assets[path]=loaded[index]!;});
 return <ImageAssetsContext.Provider value={assets}>{scene.text_stack.length&&!style.text3d.flat?<TextAssets path={style.fonts.heading}>{children}</TextAssets>:children}</ImageAssetsContext.Provider>;
}

function TextAssets({path,children}:{path:string;children:ReactNode}):ReactNode{const font=useFont(path);return font?children:null;}
