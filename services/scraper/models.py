"""
Request/Response Models

Pydantic models for API request validation.
"""

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel


# =============================================================================
# Existing Models
# =============================================================================


class CareerScrapeRequest(BaseModel):
    """Request for single career page scrape."""
    domain: str
    company_name: str
    career_page_url: Optional[str] = None


class CareerBatchRequest(BaseModel):
    """Request for batch career page scrape."""
    companies: list[dict]


class GalleryScrapeRequest(BaseModel):
    """Request for startups.gallery scrape."""
    cutoff_time: datetime


class WebsiteScrapeRequest(BaseModel):
    """Request for generic website scrape."""
    url: str
    extract_links: bool = True
    extract_text: bool = True


# =============================================================================
# Job Queue Models
# =============================================================================


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ScrapeJob(BaseModel):
    """Represents a queued scrape job."""
    id: str
    job_type: str
    company_id: str
    payload: dict
    webhook_url: str
    status: JobStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[dict] = None
    error: Optional[str] = None
    retry_count: int = 0
    webhook_sent: Optional[bool] = None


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
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None
