"""Stage 09 caches rendered pictures and produces the final normalized audio/video."""
import json
import hashlib
import shutil
import time
from pathlib import Path
from guideforge.render import RenderRun
from guideforge.audio_mix import build_mix, mux_final
from guideforge.platform_utils import atomic_bytes
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage,StageResult
from guideforge.errors import RenderError
from guideforge.platform_utils import atomic_text
from guideforge.render import renderer_available,render_video,render_still,probe_output
from guideforge.render_manifest import build_manifest
from guideforge.visual_utils import contact_sheet


def register(registry: StageRegistry) -> None:
    @registry.register
    class RenderStage(Stage):
        name='render';order=9;version='5'
        reads=['scene_plan','voice','visuals']
        uses_style=True;uses_llm=False;uses_gpu=False
        config_keys=('render','video','audio')

        def run(self,ctx: JobContext) -> StageResult:
            folder=ctx.stage_dir(self.name)
            if not renderer_available(ctx.root) or not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
                if ctx.config.providers.image=='fake':
                    warning='Render skipped: Node, Remotion, ffmpeg or ffprobe missing; run the platform setup script'
                    atomic_text(folder/'render.md','# Render skipped\n\n'+warning+'\n')
                    # Keep the original foundation's explicit fake-export fixture on Node-free hosts.
                    (folder/'video.mp4').write_bytes(b'GuideForge dry-run placeholder: rendering skipped; not a playable video.\n')
                    return StageResult(status='skipped',data={'fake':True},files={'video':'video.mp4','summary':'render.md'},warnings=[warning])
                raise RenderError('Node, Remotion, ffmpeg and ffprobe are required; run the platform setup script')
            started=time.monotonic();warnings=[]
            manifest=build_manifest(ctx,warnings=warnings);path=folder/'render_manifest.json';public=folder/'public'
            run,cached=render_cached(ctx,path,public,folder/'video_noaudio.mp4')
            warnings.extend(run.warnings)
            stills=folder/'stills';stills.mkdir(exist_ok=True);images=[];files={'video':'video_noaudio.mp4','manifest':'render_manifest.json','sheet':'render_sheet.jpg','json':'render.json','summary':'render.md'}
            from guideforge.paths import sanitize_name
            for scene in manifest['scenes']:
                image=stills/f"{sanitize_name(scene['id'])}.jpg"
                if cached:
                    from guideforge.media import extract_frame
                    extract_frame(folder/'video_noaudio.mp4',(scene['start_f']+scene['end_f'])/2/manifest['fps'],image)
                else:
                    result=render_still(path,public,image,(scene['start_f']+scene['end_f'])//2,0.5,config=ctx.config,root=ctx.root,report=ctx.report_progress)
                    warnings.extend(result.warnings)
                images.append(image);files[f"still_{scene['id']}"]=image.relative_to(folder).as_posix()
            contact_sheet(images,[scene['id'] for scene in manifest['scenes']],folder/'render_sheet.jpg')
            info=probe_output(folder/'video_noaudio.mp4',manifest,scale=ctx.render_scale)
            info.update(video_cached=cached,gl=run.gl,seconds_taken=time.monotonic()-started,warnings=list(dict.fromkeys(warnings)))
            build_mix(ctx)
            warnings.extend(json.loads((folder/'audio.json').read_text(encoding='utf-8')).get('warnings',[]))
            info['warnings']=list(dict.fromkeys(warnings))
            mux_final(folder,ctx.config.audio)
            files.update(video='final.mp4',video_noaudio='video_noaudio.mp4',mix='mix.wav',audio='audio.json')
            atomic_text(folder/'render.json',json.dumps(info,indent=2))
            lines=['# Render','',f"Frames: {info['frames']}; duration: {info['duration']:.3f} seconds",f"Size: {info['size'][0]}x{info['size'][1]}; fps: {info['fps']:g}",f"GL: {info['gl']}; render seconds: {info['seconds_taken']:.3f}",f'Audio: mixed and normalized; video cached: {cached}.',*('- Warning: '+warning for warning in info['warnings'])]
            atomic_text(folder/'render.md','\n'.join(lines)+'\n')
            if not ctx.config.render.keep_public:shutil.rmtree(public)
            return StageResult(data=info,files=files,warnings=info['warnings'])


def video_cache_key(manifest: Path, root: Path) -> str:
    fingerprint=hashlib.sha256(manifest.read_bytes())
    for source in [*sorted((root/'remotion/src').rglob('*')),root/'remotion/package-lock.json']:
        if source.is_file():fingerprint.update(hashlib.sha256(source.read_bytes()).digest())
    return fingerprint.hexdigest()


def render_cached(ctx: JobContext, path: Path, public: Path, output: Path) -> tuple[RenderRun,bool]:
    cache=ctx.job_dir.parent.parent/'cache/render'/f'{video_cache_key(path,ctx.root)}.mp4'
    if cache.is_file():
        shutil.copyfile(cache,output)
        return RenderRun('cache',0,[]),True
    run=render_video(path,public,output,scale=ctx.render_scale,config=ctx.config,root=ctx.root,report=ctx.report_progress)
    cache.parent.mkdir(parents=True,exist_ok=True)
    atomic_bytes(cache,output.read_bytes())
    return run,False
