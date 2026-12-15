"""Owner-managed asset inventory, selection and background settings."""
import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any
from guideforge.errors import GuideForgeError
from guideforge.paths import repo_root,sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.styles import effective_files,profile_folder

BACKGROUND_EXTENSIONS=frozenset({".png",".jpg",".jpeg",".webp",".mp4",".mov",".webm"})
AUDIO_EXTENSIONS=frozenset({".mp3",".wav",".m4a"})
VIDEO_EXTENSIONS=frozenset({".mp4",".mov",".webm"})

def asset_files(kind: str,root: Path | None = None) -> list[Path]:
    folder=(root or repo_root())/"assets"/kind
    extensions=BACKGROUND_EXTENSIONS if kind=="backgrounds" else AUDIO_EXTENSIONS
    return sorted((p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in extensions),key=lambda p:p.name) if folder.exists() else []

def music_inventory(root: Path | None = None) -> list[dict]:
    root=root or repo_root();index=root/"assets/music/index.json"
    entries=json.loads(index.read_text(encoding="utf-8")) if index.is_file() else []
    lookup={entry["file"]:entry["moods"] for entry in entries}
    return [{"path":path,"moods":lookup.get(path.name,[path.stem.split("_",1)[0]])} for path in asset_files("music",root)]

def background_path(name: str,root: Path | None = None) -> Path:
    if name!=Path(name).name or sanitize_name(name)!=name:
        raise GuideForgeError("Background must be a safe file name inside assets/backgrounds")
    path=(root or repo_root())/"assets/backgrounds"/name
    if path not in asset_files("backgrounds",root):
        raise GuideForgeError(f"Unknown background: {name}")
    return path

def add_background(source: Path,name: str | None = None,*,force: bool = False,root: Path | None = None) -> Path:
    source=Path(source)
    if source.stat().st_size>25*1024*1024:raise GuideForgeError('Asset exceeds 25 MB')
    target_name=sanitize_name(name or source.name)
    if not Path(target_name).suffix:
        target_name+=source.suffix.lower()
    if Path(target_name).suffix.lower() not in BACKGROUND_EXTENSIONS:
        raise GuideForgeError("Unsupported background file type")
    target=(root or repo_root())/"assets/backgrounds"/target_name
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_symlink():
        raise GuideForgeError("Background destination must not be a symlink")
    if target.exists() and not force:
        raise GuideForgeError("Background already exists; use --force to replace it")
    if source.resolve()!=target.resolve():
        shutil.copyfile(source,target)
    return target

def set_background(name: str,style: str | None = None,*,root: Path | None = None) -> Path:
    root=root or repo_root()
    if name!="none":
        background_path(name,root)
    profile=style or "default"
    path=profile_folder(root/"style",profile)/"visual.json"
    effective=effective_files(root/"style",profile)["visual.json"]
    data=json.loads(effective.read_text(encoding="utf-8"))
    data.setdefault("background",{"fit":"cover"})["active"]="" if name=="none" else name
    data["background"]["file"]="" if name=="none" else name
    data["background"].setdefault("mode","fallback")
    atomic_text(path,json.dumps(data,indent=2,ensure_ascii=False)+"\n")
    return path

def list_backgrounds(style: str = "default",*,root: Path | None = None) -> list[dict]:
    root=root or repo_root()
    visual=json.loads(effective_files(root/"style",style)["visual.json"].read_text(encoding="utf-8"))
    return [{"file":p.name,"active":p.name==visual.get("background",{}).get("active")} for p in asset_files("backgrounds",root)]

def music_choice(mood: str,job_id: str,volume_db: float,root: Path) -> dict | None:
    matches=[item["path"] for item in music_inventory(root) if mood in item["moods"]]
    if mood=="none" or not matches:
        return None
    seed=int(hashlib.sha256(job_id.encode("utf-8")).hexdigest()[:16],16)
    path=random.Random(seed).choice(matches)
    return {"file":path.relative_to(root/"assets").as_posix(),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"mood":mood,"volume_db":volume_db}

def sfx_choice(name: str,scene_id: str,volume_db: float,root: Path) -> dict | None:
    path=next((p for p in asset_files("sfx",root) if p.stem==name),None)
    return {"scene_id":scene_id,"file":path.relative_to(root/"assets").as_posix(),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"volume_db":volume_db} if path else None

def inventory_hash(root: Path) -> list[tuple[str,str]]:
    paths=[p for kind in ("backgrounds","music","sfx") for p in asset_files(kind,root)]
    index=root/"assets/music/index.json"
    if index.is_file():
        paths.append(index)
    return [(p.relative_to(root).as_posix(),hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]

def check_assets(console: Any,root: Path | None = None) -> int:
    try:
        return _check_assets(console,root)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        console.print(f"WARN: cannot inspect some assets: {exc}",markup=False)
        return 0

def _check_assets(console: Any,root: Path | None = None) -> int:
    root=root or repo_root()
    from guideforge.motion_vocab import load_vocab
    vocab=load_vocab(root)
    for path in asset_files("backgrounds",root):
        console.print(f"Background: {path.name}",markup=False)
    music=music_inventory(root)
    for item in music:
        console.print(f"Music: {item['path'].name}: {', '.join(item['moods'])}",markup=False)
    effects=asset_files("sfx",root)
    for path in effects:
        console.print(f"SFX: {path.name}",markup=False)
    for mood in vocab["music_moods"]:
        if mood!="none" and not any(mood in item["moods"] for item in music):
            console.print(f"WARN: no music for mood {mood}")
    for name in vocab["sfx"]:
        if name!="none" and not any(p.stem==name for p in effects):
            console.print(f"WARN: no SFX file for {name}")
    return 0


def _add_audio(source: Path,kind: str,name: str, *, root: Path | None = None,force: bool = False) -> Path:
    if source.stat().st_size>25*1024*1024:raise GuideForgeError('Asset exceeds 25 MB')
    if source.suffix.lower() not in AUDIO_EXTENSIONS:raise GuideForgeError('Use mp3, wav or m4a audio')
    target=(root or repo_root())/'assets'/kind/(sanitize_name(name)+source.suffix.lower());target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and not force:raise GuideForgeError('Asset already exists; choose another name or use --force')
    shutil.copyfile(source,target);return target


def add_music(source: Path,mood: str, *, root: Path | None = None,force: bool = False) -> Path:
    from guideforge.motion_vocab import load_vocab
    root=root or repo_root()
    if mood not in load_vocab(root)['music_moods']:raise GuideForgeError('Choose a music mood from run.py vocab show')
    target=_add_audio(source,'music',mood+'_'+source.stem,root=root,force=force);index=root/'assets/music/index.json';items=json.loads(index.read_text(encoding='utf-8')) if index.is_file() else [];items=[item for item in items if item['file']!=target.name];items.append({'file':target.name,'moods':[mood]});atomic_text(index,json.dumps(items,indent=2)+'\n')
    from guideforge.config import load_config
    if load_config(root).audio.music_analyze_on_add:
        try:
            from guideforge.music import analyze_tracks
            analyze_tracks(target.name,root=root)
        except Exception:
            # Keep a valid asset entry if analysis tools/audio are unavailable.
            import logging
            logging.getLogger('guideforge.music').warning('Music added but analysis unavailable; run music analyze later')
    return target


def add_sfx(source: Path,name: str, *, root: Path | None = None,force: bool = False) -> Path:
    from guideforge.motion_vocab import load_vocab
    if name not in load_vocab(root)['sfx'] or name=='none':raise GuideForgeError('Choose a supported SFX name from run.py vocab show')
    return _add_audio(source,'sfx',name,root=root,force=force)


def add_font(source: Path,name: str | None = None, *, root: Path | None = None,force: bool = False) -> Path:
    from guideforge.fonts import add_font as install_font
    if source.stat().st_size>25*1024*1024:raise GuideForgeError('Asset exceeds 25 MB')
    return install_font(source,name,root=root,force=force)
