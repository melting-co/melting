"""Pydantic models for job scraping results."""

from typing import List, Optional

from pydantic import BaseModel


class ExtractedJob(BaseModel):
    """
    Raw job data from LLM extraction.

    Uses Pydantic BaseModel for OpenAI structured output compatibility.
    """

    title: str
    application_url: str
    location: Optional[str] = None
    department: Optional[str] = None
    employment_type: Optional[str] = None  # Full-time, Part-time, Contract, Internship
    remote_status: Optional[str] = None  # Remote, Hybrid, On-site


class DiscoveryResult(BaseModel):
    """Result from scraping a company's career page."""

    career_page_url: Optional[str] = None
    jobs: List[ExtractedJob] = []
    raw_content_length: int = 0
    source: Optional[str] = None  # ashby, lever, greenhouse, yc, dover, company_site
    error: Optional[str] = None
