"""
Common Response Models

Cross-cutting models used by multiple managers for async operations,
webhook processing, and other shared patterns.
"""

from typing import Literal, Optional

from pydantic import BaseModel

from melting.core.models.jobs import Job


# =============================================================================
# Async Operation Status (for trigger_* methods)
# =============================================================================


class AsyncOperationStatus(BaseModel):
    """
    Status response for async operations like job discovery, contact search, etc.

    Used by: trigger_job_discovery, trigger_contact_search, trigger_news_discovery,
             trigger_job_enrichment
    """

    status: Literal["queued", "pending", "processing", "complete", "failed"]
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    message: Optional[str] = None
    contacts_found: Optional[int] = None


# =============================================================================
# Webhook Processing Results (for process_* methods)
# =============================================================================


class WebhookProcessingResult(BaseModel):
    """
    Result from processing scraper webhook callbacks.

    Used by: process_career_scrape_result, process_news_crawl_result,
             process_job_enrichment_result, and their failure variants
    """

    status: Literal["success", "failed"]
    job_count: Optional[int] = None
    article_count: Optional[int] = None
    job: Optional[Job] = None
    error: Optional[str] = None
