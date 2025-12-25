"""
Jobs module - job fetching and routing logic.

Provides:
- Job board type detection and routing
- Smart job fetching (ATS API or browser scraping)
- Pluggable ATS registry for extensibility
"""

from .ats_clients import ats_registry
from .ats_registry import ATSClient, ATSRegistry
from .job_board_router import build_job_board_url, detect_job_board
from .job_fetcher import fetch_jobs

__all__ = [
    "ATSClient",
    "ATSRegistry",
    "ats_registry",
    "build_job_board_url",
    "detect_job_board",
    "fetch_jobs",
]
