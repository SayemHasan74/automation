import {ThreeCanvas} from '@remotion/three';import type {Manifest} from '../types';import {useFont} from './fontCache';import {Text3D} from './Text3D';import {TextLighting} from './TextLighting';import {cachedGeometry} from './geometry';import {fitFontHeight,visibleWidth} from './textLayout';
export function GlyphTest({manifest}:{manifest:Manifest}){
 const font=useFont(manifest.fonts.heading);if(!font)return null;
 const text='OAB8 PQRD g@ 069',fov=manifest.style.motion.fov;const unit=cachedGeometry(font.path,font.font,text,1,0,0).width;
 const height=fitFontHeight(0.4,unit,0.65*visibleWidth(0.3,manifest.width/manifest.height,fov));
 return <div style={{position:'absolute',inset:0,background:manifest.style.colors.shadow}}><ThreeCanvas width={manifest.width} height={manifest.height} camera={{fov,position:[0,0,1/Math.tan(fov*Math.PI/360)]}}><TextLighting/>{[text,'a'].map((line,index)=><Text3D key={line} text={line} role="headline" font={font} color={manifest.style.colors.primary} fontHeight={index?0.28:height} depthRatio={Math.min(0.06,manifest.style.text3d.depth)} bevelRatio={Math.min(0.003,manifest.style.text3d.bevel)} shadowStrength={0.3} position={[0,index?-0.45:0.15,0.3]} enter="fade" exit="fade" frameInfo={{frame:1,appear_f:0,exit_start_f:100,enter_frames:0,exit_frames:0,rotation_y:25*Math.PI/180,side_darken:manifest.style.text3d.side_darken}}/>)}</ThreeCanvas></div>;
}
