"""
Jobs module - job fetching and routing logic.

Provides:
- Job board type detection and routing
- Smart job fetching (ATS API or browser scraping)
"""

from .job_board_router import build_job_board_url, detect_job_board
from .job_fetcher import fetch_jobs

__all__ = [
    "build_job_board_url",
    "detect_job_board",
    "fetch_jobs",
]
