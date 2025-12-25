"""
Jobs module - job fetching and routing logic.

Provides:
- Job board type detection and routing
- Smart job fetching (ATS API or browser scraping)
"""

from .job_board_router import detect_job_board, build_job_board_url
from .job_fetcher import fetch_jobs

__all__ = [
    "detect_job_board",
    "build_job_board_url",
    "fetch_jobs",
]
