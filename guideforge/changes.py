"""Compare meaningful outputs and write a truthful, portable before/after report."""
import hashlib
import json
from pathlib import Path
from typing import Any
from guideforge.platform_utils import atomic_text


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def primary(folder: Path,stage: str) -> Any:
    names={'script':'script.json','scene_plan':'scene_plan.json','voice':'voice.json','visuals':'visuals.json','audio':'audio.json','render':'render.json','packaging':'packages.json'}
    value=read(folder/names.get(stage,'result.json'))
    if stage=='script':return {'beats':value.get('beats',[]),'title':value.get('title_idea'),'hook':value.get('hook')}
    if stage=='voice':return {**{key:value.get(key) for key in ('voice','rate','pitch','volume')},'duration_ms':read(folder/'timeline.json').get('duration_ms'),'audio':file_hash(folder/'narration.wav')}
    if stage=='visuals':return {s['scene_id']:{key:file_hash(folder/s[key]) if s.get(key) else None for key in ('image','depth','fg','bg')} for s in value.get('scenes',[])}
    if stage=='render':return {'duration':value.get('duration'),'frames':value.get('frames'),'video':file_hash(folder/'final.mp4'),'audio':read(folder/'audio.json')}
    if stage=='scene_plan':return {'music_mood':value.get('music_mood'),'scenes':value.get('scenes',[])}
    return value


def file_hash(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def compare_versions(before: Path,after: Path,stage: str) -> dict[str,Any]:
    left=primary(before,stage);right=primary(after,stage);items=[]
    def walk(a: Any,b: Any,key: str = '') -> None:
        if a==b:return
        if isinstance(a,dict) and isinstance(b,dict):
            for name in sorted(set(a)|set(b)):walk(a.get(name),b.get(name),f'{key}.{name}'.strip('.'))
        elif isinstance(a,list) and isinstance(b,list):
            for index in range(max(len(a),len(b))):walk(a[index] if index<len(a) else None,b[index] if index<len(b) else None,f'{key}[{index+1}]')
        else:items.append({'item':key,'before':a,'after':b})
    walk(left,right)
    summary=f'{stage}: '+(f'{len(items)} changed items.' if items else 'Nothing changed because the primary output is identical.')
    return {'stage':stage,'changed':bool(items),'summary':summary,'items':items}


def write_changes(before: Path,after: Path,stage: str) -> dict:
    result=compare_versions(before,after,stage)
    atomic_text(after/'changes.json',json.dumps(result,indent=2,ensure_ascii=False))
    lines=['# Changes','',result['summary'],'']
    for item in result['items']:lines.append(f"- {item['item']}: {str(item['before'])[:240]} → {str(item['after'])[:240]}")
    atomic_text(after/'changes.md','\n'.join(lines)+'\n');return result


def job_diff(job_id: str,stage: str,v1: int,v2: int, *, config: Any = None,root: Path | None = None) -> dict:
    from guideforge.job_runtime import open_job
    from guideforge.core.registry import get_stages
    with open_job(job_id,config=config,root=root) as ctx:
        target=next((s for s in get_stages() if s.name==stage),None)
        if target is None:raise ValueError('Unknown stage')
        parent=ctx.job_dir/f'{target.order:02}_{stage}'
        if not all((parent/f'v{v}/.done').exists() for v in (v1,v2)):raise ValueError('Choose two completed versions')
        return compare_versions(parent/f'v{v1}',parent/f'v{v2}',stage)
