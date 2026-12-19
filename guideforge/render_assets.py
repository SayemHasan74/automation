"""Copied public assets and alpha-only shadows for a portable Remotion server."""
import shutil
from pathlib import Path
from typing import Any
from PIL import Image,ImageFilter
from guideforge.errors import RenderError
from guideforge.paths import sanitize_name
from guideforge.assets import background_path


def motion_defaults() -> dict[str,Any]:
    return {"depth_strength":0.30,"plane_margin_max":1.35,"fov":38,"vignette":0.35,"light_sweep":True,"shadow":{"opacity":0.5,"blur_px":18,"offset":[0.03,-0.04]},"split":{"margin_pct":4,"top_pct":7,"height_pct":58,"radius_px":36}}


def shadow_image(foreground: Path,out_path: Path,blur_px: float) -> Path:
    with Image.open(foreground) as image:
        alpha=image.convert("RGBA").getchannel("A").filter(ImageFilter.GaussianBlur(blur_px))
        shadow=Image.new("RGBA",image.size,(0,0,0,0));shadow.putalpha(alpha)
        out_path.parent.mkdir(parents=True,exist_ok=True);shadow.save(out_path)
    return out_path


def subject_center(foreground: Path | None) -> list[float]:
    if foreground is None:return [0.5,0.5]
    import numpy as np
    with Image.open(foreground) as image:
        alpha=np.asarray(image.convert("RGBA"))[:,:,3]
    y,x=np.nonzero(alpha>128)
    return [float(x.mean()/alpha.shape[1]),float(y.mean()/alpha.shape[0])] if len(x) else [0.5,0.5]


def contained_file(base: Path,relative: str,scene_id: str) -> Path:
    path=Path(relative)
    if path.is_absolute() or '..' in path.parts:
        raise RenderError(f"Scene {scene_id}: unsafe path {relative}")
    source=base/path
    if not source.is_file() or not source.resolve().is_relative_to(base.resolve()):
        raise RenderError(f"Scene {scene_id}: missing or unsafe file {relative}")
    return source


def prepare_public(visuals: dict[str,Any],visuals_dir: Path,public: Path,root: Path,motion: dict[str,Any],active_background: str = "", *, allow_map_video: bool = True) -> tuple[dict[str,dict[str,Any]],str]:
    public.mkdir(parents=True,exist_ok=True);result={};used=set()
    for scene in visuals['scenes']:
        identifier=scene['scene_id'];safe=sanitize_name(identifier)
        if safe in used:raise RenderError(f"Scene path collision: {identifier}")
        used.add(safe);target=public/'scenes'/safe;target.mkdir(parents=True,exist_ok=True)
        item={key:None for key in ('image','depth','fg','bg','shadow','background_video')}
        for key in ('image','depth','fg','bg'):
            if scene.get(key):
                source=contained_file(visuals_dir,scene[key],identifier)
                destination=target/f'{key}.png'
                with Image.open(source) as opened:opened.save(destination,format='PNG')
                item[key]=destination.relative_to(public).as_posix()
        if allow_map_video and scene.get('source_map_clip'):
            source=contained_file(visuals_dir,scene['source_map_clip'],identifier);destination=target/'map_zoom.mp4';shutil.copyfile(source,destination)
            item['map_video']=destination.relative_to(public).as_posix()
        if scene.get('source_map_files'):
            item['map_images']=[]
            for index,relative in enumerate(scene['source_map_files']):
                source=contained_file(visuals_dir,relative,identifier);destination=target/f'map_{index+1:02}.png'
                with Image.open(source) as opened:opened.save(destination,format='PNG')
                item['map_images'].append(destination.relative_to(public).as_posix())
        if not item['image']:raise RenderError(f"Scene {identifier}: missing image path")
        if item['fg']:
            shadow_image(target/'fg.png',target/'shadow.png',motion['shadow']['blur_px'])
            item['shadow']=(target/'shadow.png').relative_to(public).as_posix()
        if scene.get('background_video'):
            source=contained_file(root/'assets/backgrounds',scene['background_video'],identifier)
            destination=public/'backgrounds'/sanitize_name(source.name);destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
            item['background_video']=destination.relative_to(public).as_posix()
        item['subject_center']=subject_center(target/'fg.png' if item['fg'] else None)
        result[identifier]=item
    backdrop=''
    if active_background:
        source=background_path(active_background,root)
        destination=public/'backgrounds'/sanitize_name(source.name);destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
        backdrop=destination.relative_to(public).as_posix()
    return result,backdrop
