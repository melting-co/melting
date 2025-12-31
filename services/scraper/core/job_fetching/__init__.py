"""
Job fetching module - smart routing for job scraping.

Provides:
- fetch_company_jobs(): Get all jobs from a company's career page
- fetch_job_content(): Get full content of a single job listing
- Job board type detection and routing
"""

from .job_board_router import build_job_board_url, detect_job_board
from .job_fetcher import fetch_company_jobs, fetch_job_content

__all__ = [
    "build_job_board_url",
    "detect_job_board",
    "fetch_company_jobs",
    "fetch_job_content",
]
