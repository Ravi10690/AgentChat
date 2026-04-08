"""
Centralised logging for the agent chatbot.

Log levels:
  DEBUG   — verbose internal detail (token streaming, raw events)
  INFO    — normal step-by-step flow (node entered, tool called, etc.)
  WARNING — recoverable issues
  ERROR   — failures that surface to the user

Usage:
  from agent.logger import get_logger
  log = get_logger(__name__)
  log.info("doing something")

Log output goes to:
  - Console  (coloured, INFO+ by default)
  - logs/agent.log  (plain text, DEBUG+, rotating 5 MB × 3 files)

Set LOG_LEVEL=DEBUG in .env to see full detail.
"""

import logging
import logging.handlers
import os
from pathlib import Path

# ── Colours for the console handler ────────────────────────────────────────
_COLOURS = {
    "DEBUG":    "\033[36m",   # cyan
    "INFO":     "\033[32m",   # green
    "WARNING":  "\033[33m",   # yellow
    "ERROR":    "\033[31m",   # red
    "CRITICAL": "\033[35m",   # magenta
}
_RESET = "\033[0m"


class _ColouredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        colour = _COLOURS.get(record.levelname, "")
        record.levelname = f"{colour}{record.levelname:<8}{_RESET}"
        return super().format(record)


# ── Module-level setup (runs once on first import) ──────────────────────────
_LOG_DIR = Path(__file__).parent.parent / "logs"
_LOG_DIR.mkdir(exist_ok=True)

_LOG_LEVEL_NAME = os.getenv("LOG_LEVEL", "INFO").upper()
_LOG_LEVEL = getattr(logging, _LOG_LEVEL_NAME, logging.INFO)

_root = logging.getLogger("agent")
_root.setLevel(logging.DEBUG)          # root captures everything; handlers filter

if not _root.handlers:
    # Console — coloured, respects LOG_LEVEL
    _console = logging.StreamHandler()
    _console.setLevel(_LOG_LEVEL)
    _console.setFormatter(
        _ColouredFormatter(
            fmt="%(asctime)s  %(levelname)s  %(name)s — %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    _root.addHandler(_console)

    # Rotating file — always DEBUG
    _file = logging.handlers.RotatingFileHandler(
        _LOG_DIR / "agent.log",
        maxBytes=5 * 1024 * 1024,   # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    _file.setLevel(logging.DEBUG)
    _file.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    _root.addHandler(_file)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'agent' namespace."""
    # Strip leading package prefix so names stay short
    short = name.replace("agent.", "") if name.startswith("agent.") else name
    return _root.getChild(short)
