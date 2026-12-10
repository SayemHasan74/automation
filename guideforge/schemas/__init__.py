"""Read structured-output schemas freshly from the package."""
import json
from pathlib import Path
from typing import Any
from guideforge.prompts import task_file


def load_schema(name: str) -> dict[str, Any]:
    if name=='scene_plan':
        from guideforge.motion_vocab import load_vocab, build_scene_plan_schema
        return build_scene_plan_schema(load_vocab())
    schema=json.loads((Path(__file__).parent / f"{task_file(name)}.json").read_text(encoding="utf-8"))
    if name=='render_manifest':
        from guideforge.motion_vocab import load_vocab
        vocab=load_vocab()
        item=schema['properties']['scenes']['items']['properties']['text_stack']['items']['properties']
        for key,kind in [('enter','text_enter'),('exit','text_exit'),('role','text_roles')]:
            item[key]['enum']=list(vocab[kind])
        schema['properties']['style']['properties']['captions']['properties']['style']['enum']=list(vocab['caption_styles'])
    return schema
