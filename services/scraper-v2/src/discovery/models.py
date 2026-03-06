"""Pydantic models for job discovery results."""

from typing import List, Optional

from pydantic import BaseModel


class ExtractedJob(BaseModel):
    """Raw job data from LLM extraction or ATS client."""

    title: str
    application_url: str
    location: Optional[str] = None
    department: Optional[str] = None
    employment_type: Optional[str] = None
    remote_status: Optional[str] = None
    scraper_metadata: Optional[dict] = None


class LLMUsage(BaseModel):
    """Token usage from an OpenAI API call."""

    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_cents: float


class LLMExtractionResult(BaseModel):
    """Result from LLM job extraction including usage data."""

    jobs: List[ExtractedJob] = []
    llm_usage: Optional[LLMUsage] = None


class DiscoveryResult(BaseModel):
    """Result from scraping a company's career page."""

    career_page_url: Optional[str] = None
    jobs: List[ExtractedJob] = []
    source: Optional[str] = None  # ashby, lever, greenhouse, yc, dover, company_site
    llm_usage: Optional[LLMUsage] = None
    pages_scraped: int = 0
    pagination_limited: bool = False
    error: Optional[str] = None
