import {ExtrudeGeometry,ShapePath} from 'three';
import type {Font} from 'opentype.js';
export type TextGeometry={geometry:ExtrudeGeometry;width:number;height:number};
const cache=new Map<string,TextGeometry>();
export const geometryKey=(path:string,text:string,height:number,depth:number,bevel:number):string=>JSON.stringify([path,text,...[height,depth,bevel].map(n=>n.toFixed(3))]);
export function buildTextGeometry(font:Font,text:string,fontHeight:number,depthRatio:number,bevelRatio:number):TextGeometry{
 const path=font.getPath(text,0,0,1,{kerning:true});const shapes=new ShapePath();
 for(const cmd of path.commands){switch(cmd.type){case 'M':shapes.moveTo(cmd.x,-cmd.y);break;case 'L':shapes.lineTo(cmd.x,-cmd.y);break;case 'Q':shapes.quadraticCurveTo(cmd.x1,-cmd.y1,cmd.x,-cmd.y);break;case 'C':shapes.bezierCurveTo(cmd.x1,-cmd.y1,cmd.x2,-cmd.y2,cmd.x,-cmd.y);break;case 'Z':shapes.currentPath?.closePath();break;}}
 // Three r187 classifies nested contours by fill rule; no winding-flag argument.
 shapes.userData.style={fillRule:'evenodd'};
 const contours=shapes.toShapes();
 const geometry=new ExtrudeGeometry(contours,{depth:depthRatio,bevelEnabled:bevelRatio>0,bevelThickness:bevelRatio,bevelSize:bevelRatio,bevelSegments:2,curveSegments:8,steps:1});
 const h=font.charToGlyph('H').getBoundingBox();const cap=(h.y2-h.y1)/font.unitsPerEm||0.7;
 geometry.scale(fontHeight/cap,fontHeight/cap,fontHeight/cap);geometry.computeBoundingBox();
 const box=geometry.boundingBox!;const width=box.max.x-box.min.x,height=box.max.y-box.min.y;
 geometry.translate(-(box.max.x+box.min.x)/2,-(box.max.y+box.min.y)/2,0);geometry.computeBoundingBox();
 return {geometry,width,height};
}
export function cachedGeometry(path:string,font:Font,text:string,height:number,depth:number,bevel:number):TextGeometry{
 const key=geometryKey(path,text,height,depth,bevel);if(!cache.has(key))cache.set(key,buildTextGeometry(font,text,height,depth,bevel));return cache.get(key)!;
}
