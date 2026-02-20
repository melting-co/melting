"""
Job fetching module - smart routing for job scraping.

Provides:
- fetch_company_jobs(): Get all jobs from a company's career page
- fetch_job_content(): Get full content of a single job listing
"""

from .job_fetcher import fetch_company_jobs, fetch_job_content

__all__ = [
    "fetch_company_jobs",
    "fetch_job_content",
]
