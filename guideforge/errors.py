"""Explicit errors surfaced by the CLI and pipeline."""
class GuideForgeError(Exception):
    """Base application failure."""
class ConfigError(GuideForgeError):
    """Invalid configuration."""
class ToolError(GuideForgeError):
    """External command failed or timed out."""
class TransientError(GuideForgeError):
    """A stage may safely retry once."""
class QuotaExceeded(GuideForgeError):
    """A local daily quota was reached."""
class DuplicateSource(GuideForgeError):
    """Source already belongs to a job."""
class ApprovalRequired(GuideForgeError):
    """Human approval is required."""

class LLMError(GuideForgeError):
    """A non-transient Codex failure."""
class LLMAuthError(LLMError):
    """Codex is unavailable or authentication is missing."""
class LLMInputError(LLMError):
    """A prompt, schema or image is invalid."""
class LLMOutputError(LLMError):
    """A reply failed JSON/schema checks, including its repair."""
class LLMTransientError(TransientError):
    """The provider has already exhausted its configured transient retry."""

class SourceError(GuideForgeError):
    """A source cannot be downloaded or analysed without user action."""

class ValidationFailure(GuideForgeError):
    """A structured draft still violates hard checks after its single repair."""
    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("Validation failed:\n" + "\n".join(f"- {problem}" for problem in problems))

class TTSError(GuideForgeError):
    """Speech synthesis failed and needs user action."""

class ImageError(GuideForgeError):
    """Image generation or validation failed."""

class RenderError(GuideForgeError):
    """Rendering or output verification failed."""

class ImageReferenceError(ImageError):
    """The provider explicitly rejected reference format/capability, not content safety."""

class ImageSafetyError(ImageError):
    """A policy rejection that must not trigger reference-removal retries."""
