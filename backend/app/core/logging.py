"""Logging configuration for RogueAI."""

from __future__ import annotations

import logging
import os


def configure_logging() -> logging.Logger:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    return logging.getLogger("rogueai.api")


logger = configure_logging()
