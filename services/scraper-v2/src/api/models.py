"""API request/response models."""

from typing import List, Optional

from pydantic import BaseModel


class CareerScrapeRequest(BaseModel):
    """Request to queue a career page scrape."""

    company_id: str
    company_name: str
    career_page_url: str
    detected_ats: Optional[str] = None
    webhook_url: str
    alternative_sources: Optional[List[str]] = None


class CultureQueueRequest(BaseModel):
    """Request to queue a culture analysis."""

    company_id: str
    company_name: str
    website: str
    career_page_url: Optional[str] = None
    webhook_url: str


class QueueResponse(BaseModel):
    """Response after queuing a job."""

    job_id: str
    status: str  # "queued"
    is_duplicate: bool


class JobDetailRequest(BaseModel):
    """Request to queue a job detail scrape."""

    job_id: str
    application_url: str
    scraper_source: Optional[str] = None
    webhook_url: str


class JobDetailQueueResponse(BaseModel):
    """Response after queuing a job detail scrape."""

    queue_job_id: str
    job_id: str
    status: str  # "queued"
    is_duplicate: bool


class FetchJobRequest(BaseModel):
    """Request for synchronous job content fetch."""

    url: str
    scraper_source: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""

    status: str


class StatusResponse(BaseModel):
    """Detailed status response."""

    status: str
    queue: dict
    browser_pool: dict
