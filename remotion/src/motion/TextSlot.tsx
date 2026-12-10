import type {ReactNode} from 'react';
import type {Scene,Style,Word} from '../types';
import {TextStack3D} from '../text/TextStack3D';import {FlatTextStack} from '../text/FlatTextStack';
export type TextSlotProps={scene:Scene;words:Word[];fps:number;style:Style;size:{width:number;height:number};compositionFrame?:number};
export const TextSlot3D=(props:TextSlotProps):ReactNode=>!props.scene.text_stack.length||props.style.text3d.flat?null:<TextStack3D {...props}/>;
export const TextSlot2D=(props:TextSlotProps):ReactNode=>props.scene.text_stack.length&&props.style.text3d.flat?<FlatTextStack {...props}/>:null;
export const TextSlot=TextSlot2D;
