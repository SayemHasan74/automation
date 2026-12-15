from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal, TYPE_CHECKING
if TYPE_CHECKING:
    from guideforge.core.context import JobContext

@dataclass
class StageResult:
    status: Literal["done", "skipped"] = "done"
    data: dict[str, Any] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    patched: bool = False
    note: str = ""
    contract_version: str = ""

class Stage(ABC):
    name: str
    order: int
    version: str = "1"
    reads: list[str]
    uses_style: bool = False
    uses_llm: bool = False
    uses_gpu: bool = False
    config_keys: tuple[str, ...] = ()

    @abstractmethod
    def run(self, ctx: "JobContext") -> StageResult:
        """Write outputs within this stage version and return JSON-safe metadata."""
