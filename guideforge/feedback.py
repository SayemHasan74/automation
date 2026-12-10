"""Classify owner feedback, validate structured actions and remember explicit rules."""
import json
import re
from pathlib import Path
from typing import Any
import jsonschema
from guideforge.config import Config,get_config
from guideforge.errors import GuideForgeError
from guideforge.job_runtime import open_job
from guideforge.motion_vocab import load_vocab
from guideforge.part4_artifacts import draft_with_repair,stage_json
from guideforge.prompts import render_prompt,wrap_untrusted
from guideforge.schemas import load_schema
from guideforge.paths import repo_root
from guideforge.platform_utils import atomic_text

RATE=r'^[+-]\d{1,3}%$'
VOICE=r'^[a-z]{2}-[A-Z]{2}-[A-Za-z]+Neural$'

def validate_actions(data: dict, scenes: set[str], config: Config) -> list[str]:
    errors=[error.message for error in jsonschema.Draft202012Validator(load_schema('feedback')).iter_errors(data)]
    if errors:return errors
    if len(data['actions'])>config.feedback.max_actions:errors.append('Too many feedback actions')
    for action in data['actions']:
        if not action['instruction'].strip():errors.append('Instruction must be non-empty')
        if action['target']=='scene':
            if action['scene_id'] not in scenes:errors.append('Scene id must exist in the current plan')
        elif action['scene_id']:errors.append('Only scene actions may have a scene id')
        if action['voice_rate'] and not re.fullmatch(RATE,action['voice_rate']):errors.append('Invalid voice rate')
        if action['voice_name'] and not re.fullmatch(VOICE,action['voice_name']):errors.append('Invalid voice name')
    if len(data['suggested_rules'])>5 or any(len(rule)>config.feedback.rule_max_chars for rule in data['suggested_rules']):errors.append('Suggested rules exceed limits')
    return errors

def classify_feedback(ctx: Any, text: str) -> dict:
    script=stage_json(ctx,'script','json');plan=stage_json(ctx,'scene_plan','json');vocab=load_vocab(ctx.root)
    prompt=render_prompt('feedback',ctx,feedback=wrap_untrusted('owner feedback',text),beats_summary=json.dumps(script['beats']),scenes_summary=json.dumps(plan['scenes']),voice_summary=json.dumps(stage_json(ctx,'voice','json')),vocab_json=json.dumps(vocab))
    validate=lambda data:validate_actions(data,{scene['id'] for scene in plan['scenes']},ctx.config)
    if ctx.config.llm.provider=='fake':
        from guideforge.fixtures import feedback
        data=feedback();errors=validate(data)
        if errors:raise GuideForgeError('; '.join(errors))
        return data
    return draft_with_repair(ctx,'feedback',prompt,load_schema('feedback'),validate)

def add_feedback_rule(style: str | None, text: str, *, config: Config | None = None, root: Path | None = None) -> str:
    from guideforge.styles import profile_folder
    config=config or get_config();root=root or repo_root();text=text.strip()
    if not text or '\n' in text or len(text)>config.feedback.rule_max_chars:raise GuideForgeError(f'Rule must be one nonempty line, at most {config.feedback.rule_max_chars} characters')
    path=profile_folder(root/'style',style or 'default')/'feedback_rules.md'
    existing=path.read_text(encoding='utf-8') if path.is_file() else '# Feedback rules\n\n'
    bullets=[line.strip()[2:].strip() for line in existing.splitlines() if line.strip().startswith('- ') and line.strip()[2:].strip()]
    if text.casefold() in {rule.casefold() for rule in bullets}:return 'Rule already remembered.'
    if len(bullets)>=config.feedback.max_rules:return f'Rule limit ({config.feedback.max_rules}) reached. Delete old rules before adding another.'
    existing='\n'.join(line for line in existing.splitlines() if line.strip()!='-')
    atomic_text(path,existing.rstrip()+'\n- '+text+'\n')
    return f'Remembered: {text}\nSaved in {path}'
