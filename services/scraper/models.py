"""
Request/Response Models

Pydantic models for API request validation.
"""

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel


# =============================================================================
# Webhook API Version
# =============================================================================

# Increment minor version for backward-compatible changes (new optional fields)
# Increment major version for breaking changes (removed fields, type changes)
WEBHOOK_API_VERSION = "1.0"


# =============================================================================
# Scraping Request Models
# =============================================================================


class GalleryScrapeRequest(BaseModel):
    """Request for startups.gallery scrape."""
    cutoff_time: datetime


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
    webhook_api_version: str = WEBHOOK_API_VERSION
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None


# =============================================================================
# Job Detail Scraping Models
# =============================================================================


class QueueJobDetailRequest(BaseModel):
    """Request to queue a job detail scrape."""
    job_id: str  # Melting job UUID (passed through to webhook)
    application_url: str  # URL to scrape for job details
    scraper_source: Optional[str] = None  # 'greenhouse', 'lever', 'ashby', 'yc', 'dover', 'company_site'
    webhook_url: str


class QueueJobDetailResponse(BaseModel):
    """Response after queueing a job detail scrape."""
    queue_job_id: str  # Internal queue job ID
    job_id: str  # Melting job UUID (passthrough)
    status: str
    is_duplicate: bool


class JobDetailWebhookPayload(BaseModel):
    """Payload sent to main app when job detail scrape completes."""
    webhook_api_version: str = WEBHOOK_API_VERSION
    queue_job_id: str  # Internal queue job ID
    job_id: str  # Melting job UUID
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None  # Raw job description content
    content_type: Optional[Literal["markdown", "html", "text"]] = None
    scraper_source: Optional[str] = None  # Which source was used
    error: Optional[str] = None
