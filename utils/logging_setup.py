"""Application logging: rotating file in data/logs plus console. Never logs health data."""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

from config.settings import DATA_DIR

_LOGGER_NAME = "eyenova"


def get_logger() -> logging.Logger:
    log = logging.getLogger(_LOGGER_NAME)
    if log.handlers:
        return log
    log.setLevel(os.environ.get("EYENOVA_LOG_LEVEL", "INFO"))
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    log.addHandler(console)
    try:
        log_dir = DATA_DIR / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_dir / "eyenova.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        fh.setFormatter(fmt)
        log.addHandler(fh)
    except OSError:  # read-only file system: console only
        pass
    log.propagate = False
    return log
