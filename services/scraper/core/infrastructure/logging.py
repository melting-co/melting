"""
Simple logging setup for the scraper service.

Logs go to stdout - Docker/GCE captures them.
"""

import logging
import sys

from core.infrastructure.config import config


def setup_logger() -> logging.Logger:
    """Configure and return the service logger."""
    logger = logging.getLogger("scraper")
    logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # Don't add handlers if already configured
    if logger.handlers:
        return logger

    # Simple format: timestamp - level - message
    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Stdout handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


logger = setup_logger()
