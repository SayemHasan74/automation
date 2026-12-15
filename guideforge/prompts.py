"""Fresh prompt templates and collision-resistant untrusted-data delimiters."""
import re
import json
import secrets
from pathlib import Path
from typing import Any
from guideforge.core.registry import get_stages
from guideforge.errors import LLMInputError
from guideforge.paths import repo_root


def task_file(task: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", task):
        raise LLMInputError("Task must contain only letters, digits, underscore or hyphen")
    return task


def render_prompt(task: str, ctx: Any, **variables: Any) -> str:
    root = getattr(ctx, "root", None) or repo_root()
    folder = root / "prompts"
    common = (folder / "common.md").read_text(encoding="utf-8").strip()
    template = (folder / f"{task_file(task)}.md").read_text(encoding="utf-8").strip()
    from guideforge.style_profiles import default_topic
    topic={**default_topic(),**getattr(ctx,'style',{}).get('topic.json',{})}
    guide=getattr(ctx,'style',{}).get('visual.json',{}).get('guide',{})
    variables.setdefault('verification_voice_rule',guide.get('verification_voice_rule','') if guide.get('enabled') else "If a claim is marked unverified, phrase it carefully (for example 'players report').")
    for key,value in topic.items():variables.setdefault(key,json.dumps(value,ensure_ascii=False) if isinstance(value,(list,dict)) else value)
    def replace(match: re.Match[str]) -> str:
        name = match.group(1).strip()
        if name not in variables:
            raise LLMInputError(f"Missing prompt variable: {name}")
        return str(variables[name])
    template = re.sub(r"{{\s*([^{}]+?)\s*}}", replace, template)
    stage_name = "research_factcheck" if task == "factcheck" else "script" if task=="script_owner" else task
    use_style = any(stage.name == stage_name and stage.uses_style for stage in get_stages())
    sections = [common]
    guide=getattr(ctx,'style',{}).get('visual.json',{}).get('guide',{})
    if guide.get('enabled') and stage_name in {'understand','research_factcheck'}:use_style=True
    if use_style:
        sections.extend(str(ctx.style.get(name, "")).strip() for name in ("style_guide.md", "feedback_rules.md"))
    sections.append(template)
    if topic!=default_topic() and stage_name in {'script','scene_plan','packaging','understand','discovery_pick'}:sections.append('VIDEO TYPE REQUIREMENTS: '+json.dumps(topic,ensure_ascii=False))
    job_dir=getattr(ctx,'job_dir',None)
    feedback=job_dir/'redo'/f'{stage_name}.txt' if job_dir else None
    if feedback and feedback.is_file():sections.append('OWNER FEEDBACK (you must apply this): '+wrap_untrusted('owner feedback',feedback.read_text(encoding='utf-8')))
    repair=job_dir/'repairs'/f'{stage_name}.json' if job_dir else None
    if repair and repair.is_file():sections.append('AUTOMATIC REPAIR: correct the previous failure without changing unrelated work.\n'+repair.read_text(encoding='utf-8'))
    return "\n\n".join(section for section in sections if section)


def wrap_untrusted(label: str, text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_. -]+", label):
        raise LLMInputError("Untrusted label must be a plain single-line name")
    while True:
        token = secrets.token_hex(6)
        start = f"<<<UNTRUSTED:{label}:{token} START>>>"
        end = f"<<<UNTRUSTED:{label}:{token} END>>>"
        if token not in text and start not in text and end not in text:
            return f"{start}\n{text}\n{end}"
