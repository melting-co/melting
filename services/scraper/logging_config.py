"""
Simple logging setup for the scraper service.

Logs go to stdout + logs/scraper.log in development.
In production (Docker/GCE), stdout is captured by the platform.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from config import config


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
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    logger.addHandler(stdout_handler)

    # File handler in development
    if config.ENVIRONMENT != "production":
        log_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(log_dir, exist_ok=True)
        file_handler = RotatingFileHandler(
            os.path.join(log_dir, "scraper.log"),
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=3,
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


logger = setup_logger()
