"""
Logging setup for the scraper service.

Logs go to stdout + melting/logs/scraper.log in development.
In production (Docker/GCE), stdout is captured by the platform.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.config import config


def setup_logger() -> logging.Logger:
    """Configure and return the service logger."""
    logger = logging.getLogger("scraper")
    logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # Don't add handlers if already configured
    if logger.handlers:
        return logger

    # Format: timestamp - level - message
    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Stdout handler (always)
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    logger.addHandler(stdout_handler)

    # File handler in development only
    if config.ENVIRONMENT != "production":
        # logs/ directory at project root (melting/logs/)
        log_dir = Path(__file__).parent.parent.parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "scraper.log",
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=3,
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


service_logger = setup_logger()
