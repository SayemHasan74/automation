import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const vocabulary=JSON.parse(readFileSync(resolve(root,'../config/motion_vocab.json'),'utf-8'));
const registries={layouts:['SceneRenderer.tsx','layoutRegistry'],visual_sources:['BackgroundScene.tsx','visualSourceRegistry'],depth_hints:['SceneRenderer.tsx','depthHintRegistry'],camera_moves:['camera.ts','cameraMoveRegistry'],camera_focus:['camera.ts','cameraFocusRegistry'],transitions:['Transitions.tsx','transitionRegistry'],text_enter:['../text/textMotion.ts','textEnterRegistry'],text_exit:['../text/textMotion.ts','textExitRegistry'],caption_styles:['../text/CaptionLayer.tsx','captionStyleRegistry']};
let failed=false;
for(const [kind,[file,name]] of Object.entries(registries)){const source=readFileSync(resolve(root,'src/motion',file),'utf-8');const match=source.match(new RegExp(`export const ${name}\\s*=\\s*\\{([^}]+)\\}`));if(!match)throw new Error(`Missing registry ${name}`);const values=[...match[1].matchAll(/\b([a-z_][a-z0-9_]*)\s*:/g)].map(m=>m[1]);const missing=vocabulary[kind].filter(v=>!values.includes(v)),extra=values.filter(v=>!vocabulary[kind].includes(v));if(missing.length||extra.length){console.error(`${kind}: missing [${missing}], extra [${extra}]`);failed=true;}}
if(failed)process.exit(1);console.log('Motion vocabulary implementations match config');
