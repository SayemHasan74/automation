"""A registry instance avoids module-level mutable state."""
from guideforge.core.stage import Stage

class StageRegistry:
    def __init__(self) -> None:
        self._stages: dict[str, type[Stage]] = {}

    def register(self, cls: type[Stage]) -> type[Stage]:
        if cls.name in self._stages:
            raise ValueError(f"Duplicate stage {cls.name}")
        self._stages[cls.name] = cls
        return cls

    def ordered(self) -> list[Stage]:
        return [cls() for cls in sorted(self._stages.values(), key=lambda c: c.order)]

def get_stages() -> list[Stage]:
    from guideforge.stages import register_stages
    registry = StageRegistry()
    register_stages(registry)
    return registry.ordered()
