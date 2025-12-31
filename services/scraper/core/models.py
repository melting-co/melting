"""
Domain Models

Core domain models used by the job queue and workers.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobType(str, Enum):
    """Types of scraping jobs."""
    CAREER = "career"           # Career page scraping (fast, ~30s)
    JOB_DETAIL = "job_detail"   # Individual job detail fetch (fast, ~60s)
    GALLERY = "gallery"         # Startups.gallery scrape (slow, ~10min)
    SITE_CRAWL = "site_crawl"   # News/blog discovery (slow, ~1-3min)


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
