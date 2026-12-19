"""Active profile resolution; only effective files participate in its hash."""
import json
import shutil
from pathlib import Path
from typing import Any
from guideforge.errors import ConfigError
from guideforge.paths import repo_root,sanitize_name
from guideforge.platform_utils import atomic_text


def profile_names(style_dir: Path) -> list[str]:
    folder=style_dir/'profiles'
    return ['default']+sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.is_symlink()) if folder.exists() else ['default']


def profile_folder(style_dir: Path, name: str) -> Path:
    if name not in profile_names(style_dir):
        raise ConfigError(f"Unknown style profile {name!r}. Available: {', '.join(profile_names(style_dir))}")
    return style_dir if name=='default' else style_dir/'profiles'/name


def effective_files(style_dir: Path, name: str = 'default') -> dict[str,Path]:
    profile=profile_folder(style_dir,name)
    def files(folder: Path) -> dict[str,Path]:
        result={}
        for relative in ('style_guide.md','visual.json','voice.json','feedback_rules.md','pronunciation.json','topic.json'):
            path=folder/relative
            if path.is_file(): result[relative]=path
        refs=folder/'refs'
        if refs.is_dir():result.update({p.relative_to(folder).as_posix():p for p in sorted(refs.iterdir()) if p.is_file() and p.suffix.lower() in {'.jpg','.png','.webp','.jpeg'}})
        examples=folder/'examples'
        if examples.is_dir():
            result.update({p.relative_to(folder).as_posix():p for p in examples.rglob('*') if p.is_file() and not p.is_symlink()})
        return result
    result=files(style_dir)
    if name!='default': result.update(files(profile))
    return result


def list_profiles(root: Path | None = None) -> dict[str,list[str]]:
    folder=(root or repo_root())/'style'
    result={}
    for name in profile_names(folder):
        location=profile_folder(folder,name)
        result[name]=sorted(p.relative_to(location).as_posix() for p in location.rglob('*') if p.is_file() and 'profiles' not in p.relative_to(location).parts)
    return result


def new_profile(name: str, source: str = 'default', *, root: Path | None = None) -> Path:
    folder=(root or repo_root())/'style'
    if sanitize_name(name)!=name or name=='default': raise ConfigError('Choose a safe, non-default profile name')
    origin=profile_folder(folder,source)
    target=folder/'profiles'/name
    if target.exists(): raise ConfigError(f'Style profile already exists: {name}')
    shutil.copytree(origin,target,ignore=shutil.ignore_patterns('profiles'),symlinks=False)
    return target


def set_voice(voice: str, style: str | None = None, *, root: Path | None = None) -> Path:
    folder=profile_folder((root or repo_root())/'style',style or 'default')
    path=folder/'voice.json'
    data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else dict(voice='p237',speaker='p237',instruct='calm, steady, clear documentary narrator')
    data['voice']=voice
    data['speaker']=voice
    atomic_text(path,json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    return path
