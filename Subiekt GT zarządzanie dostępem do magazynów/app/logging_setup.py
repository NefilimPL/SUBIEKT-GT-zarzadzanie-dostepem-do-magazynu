from __future__ import annotations

import logging
from datetime import datetime

from app.defaults import LOG_DIR


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("subiekt_warehouse_access")
    if logger.handlers:
        return logger

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"subiekt_access_{datetime.now():%Y%m%d}.txt"

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    logger.info("Logowanie uruchomione. Plik logu: %s", log_path)
    return logger

