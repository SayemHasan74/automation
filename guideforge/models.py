"""Shared model precedence and the CLI's local model configuration operations."""
import json
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from rich.console import Console
from rich.table import Table
from guideforge.config import Config, get_config, merge
from guideforge.core.hashing import load_style
from guideforge.errors import ConfigError
from guideforge.paths import repo_root
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt
from guideforge.providers.llm.codex_cli import CodexCLI
from guideforge.schemas import load_schema


def effective_model(config: Config, task: str, *, overrides: dict[str,str] | None = None, model: str | None = None, model_for: dict[str,str] | None = None) -> tuple[str,str]:
    overrides, model_for = overrides or {}, model_for or {}
    if task in model_for:
        return model_for[task], "flag"
    if model is not None:
        return model, "flag"
    if task in overrides:
        return overrides[task], "job"
    if "default" in overrides:
        return overrides["default"], "job"
    selected = getattr(config.llm.models,task,"")
    if selected and task != "default":
        return selected, "config task"
    if config.llm.models.default:
        return config.llm.models.default, "config default"
    return "", "Codex default"


def update_local(config: Config, *, task: str | None = None, name: str = "", choice_action: str | None = None, root: Path | None = None) -> None:
    root = root or repo_root()
    path = root / "config/local.json"
    local = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if task is not None:
        if task not in type(config.llm.models).model_fields:
            raise ConfigError(f"Unknown model task: {task}. Available: {', '.join(type(config.llm.models).model_fields)}")
        update: dict[str,Any] = {"llm":{"models":{task:name}}}
    else:
        choices = list(config.llm.model_choices)
        if choice_action == "add" and name not in choices:
            choices.append(name)
        elif choice_action == "remove":
            choices = [item for item in choices if item != name]
        elif choice_action != "add":
            raise ConfigError("Expected choices add or remove")
        update = {"llm":{"model_choices":choices}}
    updated = merge(local,update)
    defaults = json.loads((root / "config/default.json").read_text(encoding="utf-8"))
    Config.model_validate(merge(defaults,updated))
    atomic_text(path,json.dumps(updated,indent=2,ensure_ascii=False)+"\n")
    get_config.cache_clear()


def show_models(config: Config, console: Console) -> None:
    table = Table("Task", "Effective model", "Source",title="GuideForge models")
    for task in type(config.llm.models).model_fields:
        name,source = effective_model(config,task)
        table.add_row(task,name or "(Codex default)",source)
    console.print(table)
    console.print("llm.model_choices: " + json.dumps(config.llm.model_choices,ensure_ascii=False))


def smoke_test(config: Config, model: str, console: Console, *, root: Path | None = None) -> bool:
    root = root or repo_root()
    style,_ = load_style(root / "style")
    ctx = SimpleNamespace(root=root,style=style)
    word = "guideforge"
    prompt = render_prompt("smoke",ctx,word=word)
    started = time.monotonic()
    try:
        result = CodexCLI(config=config,root=root).complete("smoke",prompt,schema=load_schema("smoke"),model=model)
        passed = result.json is not None and result.json.get("ok") is True and result.json.get("word") == word
        if not passed:
            console.print("FAIL: smoke reply did not return the requested word and ok=true")
    except Exception as exc:
        from guideforge.config import redact
        console.print(f"FAIL: {redact(str(exc))}")
        passed = False
    console.print(f"{'PASS' if passed else 'FAIL'} model requested={model!r} seconds={time.monotonic()-started:.2f}")
    return passed
