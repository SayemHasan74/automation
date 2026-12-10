import {Z} from '../motion/zmap';
import type {Layout} from '../vocab';
export type Role='headline'|'keyword'|'number'|'subtitle';
export const roleSizes={headline:0.30,keyword:0.22,number:0.34,subtitle:0.14};
export function fitFontHeight(role:Role|number,textWidthAtUnit:number,maxWidth:number,sizes:Record<Role,number>=roleSizes):number{return Math.min(typeof role==='number'?role:sizes[role],maxWidth/Math.max(0.001,textWidthAtUnit));}
export function visibleWidth(z:number,aspect:number,fov:number):number{return 2*(1/Math.tan(fov*Math.PI/360)-z)*Math.tan(fov*Math.PI/360)*aspect;}
export function layoutStack(items:{depth_layer:number}[],sizes:number[],overlap:number,layout:Layout,aspect:number):{x:number;y:number;z:number;scale:number}[]{
 const anchor=layout==='text_only'?0.10:layout==='split'?-0.30:0.42;
 const y=[0];for(let i=1;i<items.length;i++)y.push(y[i-1]-overlap*(sizes[i-1]+sizes[i])/2);
 if(!items.length)return [];
 const top=y[0]+sizes[0]/2,bottom=y.at(-1)!-sizes.at(-1)!/2,span=top-bottom,scale=Math.min(1,1.8/Math.max(span,0.001));
 const centered=y.map(v=>(v-(top+bottom)/2)*scale+anchor);
 const max=Math.max(...centered.map((v,i)=>v+sizes[i]*scale/2)),min=Math.min(...centered.map((v,i)=>v-sizes[i]*scale/2));
 const shift=max>0.9?0.9-max:min< -0.9?-0.9-min:0;
 return items.map((item,i)=>({x:0,y:centered[i]+shift,z:Z.text[item.depth_layer as 0|1|2|3],scale}));
}
export function layoutCaptionLines(words:unknown[],widths:number[],maxWidth:number):{index:number;x:number;y:number;line:number}[]{
 const lines:number[][]=[[]];let width=0;
 widths.forEach((w,i)=>{if(lines.at(-1)!.length&&width+w>maxWidth){lines.push([]);width=0;}lines.at(-1)!.push(i);width+=w;});
 return lines.flatMap((line,row)=>{const total=line.reduce((n,i)=>n+widths[i],0);let x=-total/2;return line.map(index=>{const position={index,x:x+widths[index]/2,y:((lines.length-1)/2-row)*0.22,line:row};x+=widths[index];return position;});});
}
export function captionAnchorY(position:string,layout:Layout):number{
 if(position==='lower_third')return layout==='split'?-0.70:-0.38;
 return position==='upper_third'?0.45:position==='bottom'?-0.62:0;
}
