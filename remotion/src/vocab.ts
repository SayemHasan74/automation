import vocabulary from '../../config/motion_vocab.json';
export default vocabulary;
export type Move = 'push_in' | 'pull_out' | 'orbit' | 'parallax_drift' | 'static';
export type Focus = 'center' | 'left' | 'right' | 'top' | 'bottom' | 'subject';
export type Transition = 'cut' | 'fade' | 'depth_wipe' | 'whip';
export type Layout = 'full_image' | 'image_with_text_stack' | 'text_only' | 'split';
export type DepthHint = 'flat' | 'ui_panel' | 'landscape' | 'foreground_subject';
export const assertNever = (value: never): never => {throw new Error(`Unhandled vocabulary value: ${String(value)}`);};
