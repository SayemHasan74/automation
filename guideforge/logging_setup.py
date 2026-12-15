"""UTF-8 rotating application and per-job logs, with redaction."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from rich.logging import RichHandler
from guideforge.config import redact

class SecretFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        if record.exc_info:
            import traceback
            record.msg += "\n" + str(redact("".join(traceback.format_exception(*record.exc_info))))
            record.exc_info = None
            record.exc_text = None
        return True

def setup_logging(data_dir: Path, job_dir: Path | None = None) -> logging.Logger:
    logger = logging.Logger("guideforge." + (job_dir.name if job_dir else "app"))
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    (data_dir / "logs").mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [RotatingFileHandler(data_dir / "logs/guideforge.log", maxBytes=5*1024*1024, backupCount=4, encoding="utf-8"), RichHandler(markup=False)]
    if job_dir:
        handlers.append(logging.FileHandler(job_dir / "job.log", encoding="utf-8"))
    from guideforge.terminal import TerminalHandler
    from guideforge.activity import current
    runtime=current();cfg=runtime.config if runtime else None
    handlers.append(TerminalHandler(data_dir/"logs/app.log",cfg))
    if job_dir:handlers.append(TerminalHandler(job_dir/"terminal.log",cfg))
    for handler in handlers:
        handler.addFilter(SecretFilter())
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger
