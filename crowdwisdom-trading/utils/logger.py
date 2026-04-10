"""utils/logger.py — structured logging."""
from __future__ import annotations
import logging, sys
from typing import Optional

def get_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    lvl = (level or "INFO").upper()
    logger.setLevel(lvl)
    h = logging.StreamHandler(sys.stdout)
    h.setLevel(lvl)
    h.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(h)
    logger.propagate = False
    return logger

def log_agent_step(logger, agent_name: str, step: str, detail: str = "", level: str = "info"):
    msg = f"[{agent_name}] {step}"
    if detail:
        msg += f" — {detail}"
    getattr(logger, level)(msg)
