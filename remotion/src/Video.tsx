import type {ReactNode} from 'react';
import {AbsoluteFill,Sequence,useCurrentFrame} from 'remotion';
import type {Manifest,Scene} from './types';
import {clamp01} from './motion/easing';
import {SceneRenderer} from './motion/SceneRenderer';
import {GlyphTest} from './text/GlyphTest';
import {CaptionLayer} from './text/CaptionLayer';
import {Transitions} from './motion/Transitions';
export function checkContiguity(manifest:Manifest):void{
 if(manifest.scenes[0]?.start_f!==0||manifest.scenes.at(-1)?.end_f!==manifest.duration_frames)throw new Error('Manifest must span its full duration');
 manifest.scenes.forEach((s,i)=>{if(s.end_f<=s.start_f||i>0&&manifest.scenes[i-1].end_f!==s.start_f)throw new Error(`Non-contiguous scene ${s.id}`);});
}
function SceneSequence({manifest,scene,index}:{manifest:Manifest;scene:Scene;index:number}):ReactNode{
 const localFrame=useCurrentFrame();const frame=localFrame+scene.start_f-scene.in_overlap_f;
 const next=manifest.scenes[index+1];
 return <Transitions type={scene.transition_in.type} frame={frame-(scene.start_f-scene.in_overlap_f)} overlap={scene.in_overlap_f} outType={next?.transition_in.type??'cut'} outFrame={frame-(scene.end_f-scene.out_overlap_f)} outOverlap={scene.out_overlap_f}><SceneRenderer scene={scene} style={manifest.style} fps={manifest.fps} size={{width:manifest.width,height:manifest.height}} index={index} compositionFrame={frame} p={clamp01((frame-scene.start_f)/(scene.end_f-scene.start_f))}/></Transitions>;
}
export const Video=(manifest:Manifest):ReactNode=>{checkContiguity(manifest);if(manifest.glyph_test)return <GlyphTest manifest={manifest}/>;return <AbsoluteFill style={{background:manifest.style.colors.shadow}}>{manifest.scenes.map((scene,index)=><Sequence key={scene.id} from={scene.start_f-scene.in_overlap_f} durationInFrames={scene.end_f-scene.start_f+scene.in_overlap_f+scene.out_overlap_f} style={{zIndex:index}}><SceneSequence manifest={manifest} scene={scene} index={index}/></Sequence>)}<div style={{position:"absolute",inset:0,zIndex:1000,pointerEvents:"none"}}><CaptionLayer manifest={manifest}/></div></AbsoluteFill>;};
