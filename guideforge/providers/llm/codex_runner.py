"""Shared Codex login, environment, serialization and isolated process boundary."""
from __future__ import annotations
import os
import shutil
from dataclasses import dataclass,field
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4
import threading
from dotenv import dotenv_values
from guideforge.config import Config,redact
from guideforge.errors import LLMAuthError
from guideforge.subprocess_utils import run_with_timeout_killtree

@dataclass
class ProcessState:
    lock: Any = field(default_factory=threading.Lock)
    auth: dict[tuple[str, str], bool] = field(default_factory=dict)
    search: dict[str, bool] = field(default_factory=dict)


@lru_cache(maxsize=1)
def process_state() -> ProcessState:
    """Only explicitly required process-wide state: serialization and CLI preflight."""
    return ProcessState()


class CodexRunner:
    config: Config
    root: Path
    data_dir: Path

    def executable(self) -> str:
        executable=shutil.which("codex")
        if executable is None:
            raise LLMAuthError("Codex CLI not found. Install it, then run: codex login")
        return executable

    def work_directory(self) -> Path:
        work=self.data_dir/"cache/llm_work"/uuid4().hex
        work.mkdir(parents=True)
        return work

    def run_process(self,args: list[str],prompt: str,timeout: int,work: Path,env: dict[str,str]) -> Any:
        from guideforge.terminal import tool_line
        tool_line('codex:cmd',__import__('json').dumps(args,ensure_ascii=False))
        return run_with_timeout_killtree(args,prompt,timeout,work,env)

    def _redact(self, text: str) -> str:
        text = str(redact(text))
        for key, value in dotenv_values(self.root / ".env", encoding="utf-8").items():
            if value and any(word in key.lower() for word in ("token", "secret", "api_key", "password")):
                text = text.replace(value, "***")
        return text

    def _environment(self) -> dict[str, str]:
        env = dict(os.environ)
        env.pop("CODEX_API_KEY", None)
        if self.config.llm.auth == "api_key":
            key = dotenv_values(self.root / ".env", encoding="utf-8").get("OPENAI_API_KEY")
            if not key:
                raise LLMAuthError("Set OPENAI_API_KEY in .env for llm.auth=api_key")
            env["CODEX_API_KEY"] = key
        return env

    def _preflight(self, executable: str, work: Path, env: dict[str, str]) -> None:
        state = process_state()
        key = (executable, self.config.llm.auth)
        if key not in state.auth:
            result = run_with_timeout_killtree([executable, "login", "status"], "", 20, work, env)
            message = (result.stdout + result.stderr).lower()
            state.auth[key] = result.returncode == 0 and not any(s in message for s in ("not logged in", "not authenticated", "logged out"))
        if not state.auth[key]:
            raise LLMAuthError("Not logged in to Codex. Run: codex login")

