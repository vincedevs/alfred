"""Logging: the terminal shows ALFRED_LOG_LEVEL (INFO by default), and every run writes a
full DEBUG log to logs/alfred-<date>-<time>.log. Logs older than KEEP_DAYS are deleted
at startup: they record what was said, and an always-on Alfred would fill the disk."""

import os
import platform
import sys
import time
from importlib.metadata import version

from loguru import logger

from alfred import display
from alfred.config import PROJECT_ROOT, SECRET_SETTINGS, Config

LOG_DIR = PROJECT_ROOT / "logs"
KEEP_DAYS = 14


def setup_logging(config: Config) -> str:
    """Returns the log file, relative to the project."""
    LOG_DIR.mkdir(exist_ok=True)
    removed = delete_old_logs()
    log_file = LOG_DIR / f"alfred-{config.now():%Y%m%d-%H%M%S}.log"
    logger.remove()
    # diagnose=False: a crash shows where it happened, never the values involved (keys)
    if display.on:  # the presentation view: only warnings and errors from the log
        logger.add(
            lambda m: display.step("⚠", m.record["message"]), level="WARNING", filter=worth_showing
        )
        logger.add(display.logged, level="WARNING", filter=worth_showing)  # the counts
    else:
        logger.add(sys.stderr, level=config.log_level, diagnose=False, filter=worth_showing)
    logger.add(log_file, level="DEBUG", backtrace=True, diagnose=False)
    logger.info(f"Logging everything to {log_file.relative_to(PROJECT_ROOT)}")
    if removed:
        logger.debug(f"Deleted {removed} log(s) older than {KEEP_DAYS} days")

    packages = ("pipecat-ai", "claude-agent-sdk", "livekit", "sounddevice", "onnxruntime")
    logger.debug(
        f"Python {platform.python_version()} on {platform.platform()}; "
        + ", ".join(f"{name} {version(name)}" for name in packages)
    )
    settings = {k: v for k, v in vars(config).items() if k not in SECRET_SETTINGS}
    logger.debug(f"Settings: {settings}")
    return str(log_file.relative_to(PROJECT_ROOT))

    # Claude signs in with one of these (never logged): see .env.example.
    if os.environ.get("ANTHROPIC_API_KEY"):
        logger.info("The agent uses ANTHROPIC_API_KEY (billed per use)")
    elif os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        logger.info("The agent uses your Claude plan (CLAUDE_CODE_OAUTH_TOKEN)")
    else:
        logger.warning("No Claude sign-in in .env: the agent's tasks will fail")


def worth_showing(record) -> bool:
    """Not Pipecat's quiet check, a warning it logs every few seconds while a task works
    (idle.py decides what quiet means); the log file still has it."""
    return not record["message"].startswith("Idle timeout detected")


def delete_old_logs() -> int:
    cutoff = time.time() - KEEP_DAYS * 86400
    old = [log for log in LOG_DIR.glob("alfred-*.log") if log.stat().st_mtime < cutoff]
    for log in old:
        log.unlink()
    return len(old)
