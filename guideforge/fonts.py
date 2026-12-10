"""Portable font selection and glyph inspection, shared with the future bot."""
import json
import shutil
from pathlib import Path
from typing import Any
from fontTools.ttLib import TTFont
from guideforge.errors import GuideForgeError
from guideforge.paths import repo_root,sanitize_name
from guideforge.styles import effective_files,profile_folder
from guideforge.platform_utils import atomic_text


def resolve_font(role: str,style: dict[str,Any],*,root: Path | None = None) -> Path:
    if role not in {'heading','body'}:raise GuideForgeError('Font role must be heading or body')
    folder=(root or repo_root())/'assets/fonts';name=style.get('fonts',{}).get(role) or f'default_{role}.woff'
    if Path(name).name!=name or sanitize_name(name)!=name or Path(name).suffix.lower() not in {'.ttf','.otf','.woff'}:
        raise GuideForgeError(f'Choose a TTF, OTF or WOFF1 file inside {folder}; WOFF2 is unsupported')
    path=folder/name
    if not path.is_file() or path.is_symlink():raise GuideForgeError(f'Unknown font {name!r}; put the file in {folder}')
    return path


def missing_glyphs(font_path: Path,text: str) -> list[str]:
    with TTFont(font_path) as font:cmap=font.getBestCmap() or {}
    return sorted({char for char in text if not char.isspace() and ord(char) not in cmap})


def list_fonts(style: str = 'default',*,root: Path | None = None) -> dict[str,Any]:
    root=root or repo_root();visual=json.loads(effective_files(root/'style',style)['visual.json'].read_text(encoding='utf-8'))
    folder=root/'assets/fonts'
    files=sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {'.ttf','.otf','.woff'} and not p.is_symlink())
    return {'files':files,**{role:resolve_font(role,visual,root=root).name for role in ('heading','body')}}


def add_font(source: Path,name: str | None = None,*,force: bool = False,root: Path | None = None) -> Path:
    if source.stat().st_size>25*1024*1024:raise GuideForgeError('Asset exceeds 25 MB')
    source=Path(source);name=sanitize_name(name or source.name)
    if not Path(name).suffix:name+=source.suffix.lower()
    if Path(name).suffix.lower() not in {'.ttf','.otf','.woff'}:raise GuideForgeError('Font must be TTF, OTF or WOFF1; WOFF2 is unsupported')
    with TTFont(source):pass
    target=(root or repo_root())/'assets/fonts'/name;target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_symlink():raise GuideForgeError('Font destination must not be a symlink')
    if target.exists() and not force:raise GuideForgeError('Font already exists; use --force to replace it')
    if source.resolve()!=target.resolve():shutil.copyfile(source,target)
    return target


def set_font(role: str,name: str,style: str | None = None,*,root: Path | None = None) -> Path:
    root=root or repo_root();profile=style or 'default';path=profile_folder(root/'style',profile)/'visual.json'
    visual=json.loads(effective_files(root/'style',profile)['visual.json'].read_text(encoding='utf-8'))
    visual.setdefault('fonts',{})[role]='' if name=='default' else name
    resolve_font(role,visual,root=root)
    atomic_text(path,json.dumps(visual,indent=2,ensure_ascii=False)+'\n');return path


def copy_fonts(style: dict[str,Any],public: Path,*,root: Path | None = None) -> dict[str,str]:
    target=public/'fonts';target.mkdir(parents=True,exist_ok=True);result={}
    for role in ('heading','body'):
        source=resolve_font(role,style,root=root);shutil.copyfile(source,target/source.name)
        result[role]=(target/source.name).relative_to(public).as_posix()
    return result
