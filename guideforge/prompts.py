"""Fresh prompt templates and collision-resistant untrusted-data delimiters."""
import re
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
    def replace(match: re.Match[str]) -> str:
        name = match.group(1).strip()
        if name not in variables:
            raise LLMInputError(f"Missing prompt variable: {name}")
        return str(variables[name])
    template = re.sub(r"{{\s*([^{}]+?)\s*}}", replace, template)
    stage_name = "research_factcheck" if task == "factcheck" else "script" if task=="script_owner" else task
    use_style = any(stage.name == stage_name and stage.uses_style for stage in get_stages())
    sections = [common]
    if use_style:
        sections.extend(str(ctx.style.get(name, "")).strip() for name in ("style_guide.md", "feedback_rules.md"))
    sections.append(template)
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
