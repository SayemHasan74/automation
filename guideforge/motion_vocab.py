"""Editable motion vocabulary and schema enum injection."""
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any
import jsonschema
from guideforge.errors import ConfigError
from guideforge.paths import repo_root


def validate_vocab(vocab: dict[str,Any]) -> list[str]:
    keys=("layouts","visual_sources","depth_hints","reference_strengths","camera_moves","camera_focus","text_roles","text_enter","text_exit","transitions","sfx","music_moods","caption_styles")
    problems=[]
    if set(vocab)!=set(keys):
        problems.append("Vocabulary must contain exactly: "+", ".join(keys))
    for key in keys:
        values=vocab.get(key)
        if not isinstance(values,list) or not values or any(not isinstance(v,str) or not re.fullmatch(r"[a-z][a-z0-9_]*",v) for v in values):
            problems.append(f"{key} must be a nonempty list of lowercase vocabulary names")
        elif len(set(values))!=len(values):
            problems.append(f"{key} contains duplicate values")
    return problems


def load_vocab(root: Path | None = None) -> dict[str,list[str]]:
    vocab=json.loads(((root or repo_root())/'config/motion_vocab.json').read_text(encoding='utf-8'))
    problems=validate_vocab(vocab)
    if problems:
        raise ConfigError("Invalid motion vocabulary: "+"; ".join(problems))
    return vocab


def build_scene_plan_schema(vocab: dict[str,list[str]]) -> dict[str,Any]:
    problems=validate_vocab(vocab)
    if problems:
        raise ConfigError("Invalid motion vocabulary: "+"; ".join(problems))
    schema=json.loads((Path(__file__).parent/'schemas/scene_plan.base.json').read_text(encoding='utf-8'))
    def inject(node: Any) -> None:
        if isinstance(node,dict):
            if 'x-vocab' in node:
                node['enum']=list(vocab[node.pop('x-vocab')])
            for value in node.values(): inject(value)
        elif isinstance(node,list):
            for value in node: inject(value)
    inject(schema)
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema
