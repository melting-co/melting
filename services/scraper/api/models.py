"""
API Request/Response Models

Pydantic models for API request validation and response serialization.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel


WEBHOOK_API_VERSION = "1.0"


class QueueCareerRequest(BaseModel):
    """Request to queue a career page scrape."""
    company_id: str
    domain: str
    company_name: str
    career_page_url: Optional[str] = None
    webhook_url: str


class QueueCareerResponse(BaseModel):
    """Response after queueing a career scrape."""
    job_id: str
    status: str
    is_duplicate: bool


class ScrapeJobWebhookPayload(BaseModel):
    """Payload sent to main app when scrape completes."""
    webhook_api_version: str = WEBHOOK_API_VERSION
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None


class QueueJobDetailRequest(BaseModel):
    """Request to queue a job detail scrape."""
    job_id: str
    application_url: str
    scraper_source: Optional[str] = None
    webhook_url: str


class QueueJobDetailResponse(BaseModel):
    """Response after queueing a job detail scrape."""
    queue_job_id: str
    job_id: str
    status: str
    is_duplicate: bool


class JobDetailWebhookPayload(BaseModel):
    """Payload sent to main app when job detail scrape completes."""
    webhook_api_version: str = WEBHOOK_API_VERSION
    queue_job_id: str
    job_id: str
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None
    content_type: Optional[Literal["markdown", "html", "text"]] = None
    scraper_source: Optional[str] = None
    error: Optional[str] = None
