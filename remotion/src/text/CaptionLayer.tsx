import {GuideCaptions} from '../motion/GuideScene';
import type {ReactNode} from 'react';import type {Manifest} from '../types';import {CaptionLayer3D} from './CaptionLayer3D';import {CaptionFlat} from './CaptionFlat';
export const CaptionOff=():ReactNode=>null;
export const captionStyleRegistry={pop3d:CaptionLayer3D,flat:CaptionFlat,off:CaptionOff};
export function CaptionLayer({manifest}:{manifest:Manifest}):ReactNode{
 if(!manifest.words.length||manifest.style.captions.mode!=='word_by_word')return null;
 if(manifest.style.guide?.enabled)return <GuideCaptions manifest={manifest}/>;
 const Component=captionStyleRegistry[manifest.style.captions.style];if(!Component)throw new Error(`Unknown caption style ${manifest.style.captions.style}`);return <Component manifest={manifest}/>;
}
