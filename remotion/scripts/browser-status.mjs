import {createRequire} from 'node:module';
import {dirname,join} from 'node:path';
import {existsSync} from 'node:fs';
const require=createRequire(import.meta.url);
// Internal read-only lookup is version-pinned along with the renderer package.
const packageRoot=dirname(require.resolve('@remotion/renderer/package.json'));
const {getRevisionInfo}=require(join(packageRoot,'dist/browser/BrowserFetcher.js'));
const info=getRevisionInfo({chromeMode:'headless-shell',version:null});
console.log(JSON.stringify({installed:info.local&&existsSync(info.executablePath)}));
if(!info.local||!existsSync(info.executablePath))process.exitCode=1;
