"""Isolated, serial Codex execution with schemas, repair, quotas and audit files."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
import time
from contextlib import closing
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

import jsonschema
from dotenv import dotenv_values
from PIL import Image, ImageOps

from guideforge.config import Config, get_config, redact
from guideforge.core.hashing import digest
from guideforge.core.quota import Quota
from guideforge.db.connection import connect, migrate
from guideforge.errors import LLMAuthError, LLMError, LLMInputError, LLMOutputError, LLMTransientError, TransientError
from guideforge.paths import ensure_data, repo_root, sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.providers.base import LLMResult
from guideforge.providers.registry import register
from guideforge.subprocess_utils import run_with_timeout_killtree
from guideforge.providers.llm.codex_runner import CodexRunner, process_state


@register("llm", "codex_cli")
class CodexCLI(CodexRunner):
    accounts_quota = True

    def __init__(self, *, config: Config | None = None, root: Path | None = None, job_dir: Path | None = None, quota: Quota | None = None) -> None:
        self.config = config or get_config()
        self.root = root or repo_root()
        self.data_dir = ensure_data(self.config, self.root)
        self.log_dir = (job_dir if job_dir is not None else self.data_dir / "logs") / "llm_calls"
        self.quota = quota

    def _increment(self) -> None:
        if self.quota is not None:
            self.quota.check_and_increment("llm_call")
        else:
            with closing(connect(self.data_dir / "guideforge.db")) as db:
                migrate(db)
                Quota(db, self.config).check_and_increment("llm_call")

    def _search_supported(self, executable: str, work: Path, env: dict[str, str]) -> bool:
        state = process_state()
        if executable not in state.search:
            result = run_with_timeout_killtree([executable, "--help"], "", 20, work, env)
            state.search[executable] = result.returncode == 0 and "--search" in result.stdout
        return state.search[executable]

    def _images(self, images: list[Path], work: Path) -> list[Path]:
        output: list[Path] = []
        for index, path in enumerate(images):
            target = work / f"image_{index}.jpg"
            try:
                with Image.open(path) as original:
                    image = ImageOps.exif_transpose(original).convert("RGB")
                    image.thumbnail((self.config.llm.image_max_side, self.config.llm.image_max_side), Image.Resampling.LANCZOS)
                    image.save(target, format="JPEG", quality=85)
            except (OSError, ValueError) as exc:
                raise LLMInputError(f"Cannot read image: {path.name}") from exc
            output.append(target)
        return output

    def _paths(self, task: str) -> tuple[Path, Path, Path]:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        numbers = [int(p.stem.split("_", 1)[0]) for p in self.log_dir.glob("*.json") if p.stem.split("_", 1)[0].isdigit()]
        base = f"{max(numbers, default=0)+1:03}_{sanitize_name(task)}"
        return self.log_dir / f"{base}.json", self.log_dir / f"{base}.prompt.txt", self.log_dir / f"{base}.response.txt"

    def _log(self, paths: tuple[Path, Path, Path], *, task: str, model: str, prompt: str, response: str, duration: float, exit_code: int | None, schema: dict | None, image_count: int, cached: bool) -> None:
        metadata, prompt_path, response_path = paths
        atomic_text(prompt_path, self._redact(prompt))
        atomic_text(response_path, self._redact(response))
        record = {"task":task, "model_requested":model, "duration_s":duration, "exit_code":exit_code, "schema_name":schema.get("title",task) if schema is not None else None, "image_count":image_count, "prompt_path":prompt_path.relative_to(self.data_dir).as_posix(), "response_path":response_path.relative_to(self.data_dir).as_posix(), "cached":cached}
        atomic_text(metadata, self._redact(json.dumps(record, indent=2, ensure_ascii=False)))

    def _invoke(self, executable: str, task: str, prompt: str, schema: dict | None, images: list[Path], model: str, timeout: int, search: bool, env: dict[str,str]) -> tuple[str, Path]:
        paths = self._paths(task)
        started = time.monotonic()
        from guideforge.activity import emit,current
        from guideforge.humanize import duration
        runtime=current()
        if runtime:emit(runtime.job_id,'llm_call',data={'task':task})
        response, code = "", None
        work = self.work_directory()
        try:
            self._preflight(executable, work, env)
            args = [executable]
            if search and self._search_supported(executable, work, env):
                args.append("--search")
            args.extend(["exec", "--skip-git-repo-check", "--sandbox", self.config.llm.sandbox])
            if model:
                args.extend(["-m", model])
            if schema is not None:
                schema_path = work / "schema.json"
                schema_path.write_text(json.dumps(schema), encoding="utf-8")
                args.extend(["--output-schema", str(schema_path)])
            last = work / "last_message.txt"
            args.extend(["-o", str(last)])
            for image in self._images(images, work):
                args.extend(["-i", str(image)])
            args.extend(self.config.llm.extra_args)
            args.append("-")
            self._increment()
            result = self.run_process(args, prompt, timeout, work, env)
            code = result.returncode
            response = last.read_text(encoding="utf-8", errors="replace") if last.exists() else ""
            if code:
                tail = "\n".join(result.stderr.splitlines()[-40:])
                raise LLMError(f"Codex exited with status {code}: {self._redact(tail)}")
            return response, paths[2]
        finally:
            if runtime:emit(runtime.job_id,'llm_done',level='success' if code==0 else 'warning',data={'task':task,'seconds':duration(time.monotonic()-started)})
            try:
                self._log(paths, task=task, model=model, prompt=prompt, response=response, duration=time.monotonic()-started, exit_code=code, schema=schema, image_count=len(images), cached=False)
            finally:
                shutil.rmtree(work)

    def _with_retry(self, *args: Any) -> tuple[str, Path]:
        for attempt in range(1 + min(1, self.config.llm.retries)):
            try:
                return self._invoke(*args)
            except TransientError as exc:
                if attempt >= min(1, self.config.llm.retries):
                    raise LLMTransientError(str(exc)) from exc
                time.sleep(5)
        raise AssertionError("Unreachable retry state")

    def complete(self, task: str, prompt: str, *, schema: dict | None = None, images: list[Path] | None = None, model: str | None = None, timeout: int | None = None, search: bool = False) -> LLMResult:
        images, model = list(images or []), model or ""
        if len(images) > self.config.llm.max_images:
            raise LLMInputError(f"At most {self.config.llm.max_images} images are allowed; got {len(images)}")
        if schema is not None:
            try:
                jsonschema.validators.validator_for(schema).check_schema(schema)
            except jsonschema.SchemaError as exc:
                raise LLMInputError(f"Invalid JSON schema: {exc.message}") from exc
        executable = self.executable()
        try:
            key = digest([task, model, prompt, schema, sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in images)])
        except OSError as exc:
            raise LLMInputError("Cannot read an input image") from exc
        cache = self.data_dir / "cache/llm" / f"{key}.json"
        with process_state().lock:
            if self.config.llm.cache and cache.exists():
                result = LLMResult(**json.loads(cache.read_text(encoding="utf-8")))
                self._log(self._paths(task),task=task,model=model,prompt=prompt,response=result.text,duration=0,exit_code=0,schema=schema,image_count=len(images),cached=True)
                return result
            env = self._environment()
            text, raw_path = self._with_retry(executable, task, prompt, schema, images, model, timeout if timeout is not None else self.config.llm.timeout_sec, search, env)
            parsed = None
            if schema is not None:
                for repair in range(2):
                    try:
                        parsed = json.loads(text)
                        jsonschema.validate(parsed, schema)
                        break
                    except (json.JSONDecodeError, jsonschema.ValidationError) as exc:
                        error = exc.message if isinstance(exc,jsonschema.ValidationError) else str(exc)
                        if repair:
                            raise LLMOutputError(f"Codex output failed validation: {self._redact(error)}. Raw output: {raw_path}") from exc
                        repair_prompt = prompt + f"\n\nYour previous reply failed validation: {error}. Reply again with ONLY valid JSON matching the schema."
                        text, raw_path = self._with_retry(executable, task, repair_prompt, schema, images, model, timeout if timeout is not None else self.config.llm.timeout_sec, search, env)
            result = LLMResult(text,parsed,model or "codex-default",{})
            if self.config.llm.cache:
                atomic_text(cache,json.dumps(asdict(result),ensure_ascii=False))
            return result
