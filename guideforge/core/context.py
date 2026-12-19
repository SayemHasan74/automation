import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from guideforge.config import Config
from guideforge.core.stage import StageResult
from guideforge.core.quota import Quota
from guideforge.db.repo import get_job
from guideforge.providers.base import LLMResult
from guideforge.errors import LLMError

@dataclass
class JobContext:
    job_id: str
    job_dir: Path
    config: Config
    style: dict[str, Any]
    providers: dict[str, Any]
    db: sqlite3.Connection
    logger: logging.Logger
    model_overrides: dict[str, str] = field(default_factory=dict)
    cli_model: str | None = None
    cli_models: dict[str, str] = field(default_factory=dict)
    directories: dict[str, Path] = field(default_factory=dict)
    results: dict[str, StageResult] = field(default_factory=dict)
    platform_specs: dict[str, dict[str, Any]] = field(default_factory=dict)
    root: Path | None = None
    render_scale: float = 1.0
    force_publish: bool = False
    dry_run: bool = False

    def model_for(self, task: str) -> str:
        from guideforge.models import effective_model
        return effective_model(self.config,task,overrides=self.model_overrides,model=self.cli_model,model_for=self.cli_models)[0]

    def stage_dir(self, name: str) -> Path:
        return self.directories[name]

    def previous(self, name: str) -> StageResult:
        return self.results[name]

    def cancel_requested(self) -> bool:
        return get_job(self.db,self.job_id)["status"] == "cancelled"

    def progress(self,percent: float | None = None,i: int | None = None,n: int | None = None,text: str | None = None) -> None:
        from guideforge.activity import progress
        progress(percent,i,n,text)

    def report_progress(self, text: str) -> None:
        self.logger.info("%s", text)
        import re
        match=re.search(r'Render(?:ed|ing) (\d+)%',text)
        if match:self.progress(percent=float(match[1]))

    def complete(self, task: str, prompt: str, *, schema: dict | None = None, images: list[Path] | None = None, search: bool = False) -> LLMResult:
        from guideforge.job_instructions import with_job_instruction
        prompt = with_job_instruction(prompt,self.job_dir,self.style)
        provider = self.providers.get("llm")
        if provider is None:
            raise LLMError("LLM provider is not configured for this job")
        if not getattr(provider, "accounts_quota", False):
            Quota(self.db,self.config).check_and_increment("llm_call")
        from guideforge.activity import emit,heartbeat
        from guideforge.humanize import duration
        import time
        if not getattr(provider,'accounts_quota',False):emit(self.job_id,'llm_call',data={'task':task})
        started=time.monotonic()
        with heartbeat(self.job_id,None,'Codex '+task):result = provider.complete(task,prompt,schema=schema,images=images,model=self.model_for(task) or None,timeout=self.config.llm.timeout_sec,search=search)
        if not getattr(provider,'accounts_quota',False):emit(self.job_id,'llm_done',data={'task':task,'seconds':duration(time.monotonic()-started)})
        emit(self.job_id,'model_used',data={'task':task,'model':result.model_used})
        self.logger.info("LLM task=%s model=%s",task,result.model_used)
        return result
