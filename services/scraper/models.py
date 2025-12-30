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


# =============================================================================
# Site Crawl Models (News/Blog Discovery)
# =============================================================================


class QueueSiteCrawlRequest(BaseModel):
    """Request to queue a news/blog discovery crawl."""
    company_id: str
    domain: str  # Company domain (e.g., "stripe.com")
    webhook_url: str  # Main app webhook to receive results


class QueueSiteCrawlResponse(BaseModel):
    """Response after queueing a site crawl."""
    job_id: str
    status: str
    is_duplicate: bool = False


class NewsArticlePayload(BaseModel):
    """A discovered news/blog article in webhook payload."""
    url: str
    title: str
    content_preview: str  # First 500 chars of article content
    published_date: Optional[str] = None


class SiteCrawlWebhookPayload(BaseModel):
    """Payload sent to main app when news discovery completes."""
    webhook_api_version: str = WEBHOOK_API_VERSION
    job_id: str  # Queue job ID
    company_id: str
    status: Literal["completed", "failed"]
    blog_url: Optional[str] = None  # Discovered blog URL
    articles: List[NewsArticlePayload] = []  # Discovered articles
    error: Optional[str] = None


# =============================================================================
# Job Types
# =============================================================================


class JobType(str, Enum):
    """Types of scraping jobs."""
    CAREER = "career"           # Career page scraping (fast, ~30s)
    JOB_DETAIL = "job_detail"   # Individual job detail fetch (fast, ~60s)
    GALLERY = "gallery"         # Startups.gallery scrape (slow, ~10min)
    SITE_CRAWL = "site_crawl"   # News/blog discovery (slow, ~1-3min)
