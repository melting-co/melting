"""
Webhook endpoints for receiving callbacks from microservices.

These endpoints are called by external services (like the scraper) to deliver
async results back to the main application.
"""

import hashlib
import hmac
import json
import os
from typing import List, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.infrastructure.logging import app_logger

# Content size limit for job detail webhooks (100KB)
MAX_JOB_CONTENT_SIZE = 100_000

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])


class ScrapeJobWebhookPayload(BaseModel):
    """Payload sent by scraper service when job completes."""
    webhook_api_version: str = "1.0"
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None


class JobDetailWebhookPayload(BaseModel):
    """Payload sent by scraper service when job detail scrape completes."""
    webhook_api_version: str = "1.0"
    queue_job_id: str  # Scraper's internal queue ID
    job_id: str        # Melting job UUID
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None  # Raw job description content
    content_type: Optional[Literal["markdown", "html", "text"]] = None
    scraper_source: Optional[str] = None  # Which source was used
    error: Optional[str] = None


class NewsArticlePayload(BaseModel):
    """A discovered news/blog article in webhook payload."""
    url: str
    title: str
    content_preview: str  # First 500 chars of article content
    published_date: Optional[str] = None


class SiteCrawlWebhookPayload(BaseModel):
    """Payload sent by scraper service when news discovery completes."""
    webhook_api_version: str = "1.0"
    job_id: str  # Queue job ID
    company_id: str
    status: Literal["completed", "failed"]
    blog_url: Optional[str] = None  # Discovered blog URL
    articles: List[NewsArticlePayload] = []  # Discovered articles
    error: Optional[str] = None


def _get_webhook_secret() -> str:
    """Get webhook secret, allowing dev default in non-production."""
    secret = os.getenv("SCRAPER_WEBHOOK_SECRET")
    if not secret:
        environment = os.getenv("ENVIRONMENT", "development").lower()
        if environment in ["production", "prod"]:
            raise RuntimeError("SCRAPER_WEBHOOK_SECRET is required in production")
        secret = "dev-webhook-secret"  # noqa: S105
    return secret


def _verify_webhook_secret(authorization: str) -> None:
    """Constant-time comparison to prevent timing attacks."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    token = authorization[7:]
    expected = _get_webhook_secret()

    if not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


def _verify_signature(payload: dict, signature: str, secret: str) -> bool:
    """
    Verify HMAC-SHA256 signature of webhook payload.

    Args:
        payload: The parsed JSON payload
        signature: The signature from X-Webhook-Signature header (format: sha256=...)
        secret: The webhook secret key

    Returns:
        True if signature is valid, False otherwise
    """
    if not signature or not signature.startswith("sha256="):
        return False

    # Recreate the payload bytes the same way the sender does
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    expected = hmac.new(
        secret.encode(),
        payload_bytes,
        hashlib.sha256
    ).hexdigest()

    # Constant-time comparison to prevent timing attacks
    return hmac.compare_digest(f"sha256={expected}", signature)


@router.post("/scraper/job-complete")
@handle_exceptions()
async def handle_scraper_job_complete(
    payload: ScrapeJobWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
):
    """
    Handle scraper job completion webhook.

    Called by the scraper service when a queued career scrape completes.
    Updates company with scraped jobs or failure status.

    Security:
        - Verifies Bearer token for authentication
        - Verifies HMAC-SHA256 signature for payload integrity
    """
    _verify_webhook_secret(authorization)

    # Verify payload signature
    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for job {payload.job_id}, "
            f"company {payload.company_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received scraper webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    from melting.core.scraper_webhook_handler import (
        handle_career_scrape_failure,
        handle_career_scrape_result,
    )

    if payload.status == "completed":
        await handle_career_scrape_result(
            company_id=payload.company_id,
            jobs=payload.jobs,
            ats_type=payload.ats_type,
            career_page_url=payload.career_page_url,
        )
        app_logger.info(
            f"Processed career scrape for company {payload.company_id}: "
            f"{len(payload.jobs or [])} jobs"
        )
    else:
        await handle_career_scrape_failure(
            company_id=payload.company_id,
            error=payload.error,
        )
        app_logger.warning(
            f"Career scrape failed for company {payload.company_id}: {payload.error}"
        )

    return {"status": "success"}


@router.post("/scraper/job-detail-complete")
@handle_exceptions()
async def handle_job_detail_complete(
    payload: JobDetailWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
):
    """
    Handle job detail scrape completion webhook.

    Called by the scraper service when a queued job detail scrape completes.
    Extracts structured data via LLM and updates the job record.

    Security:
        - Verifies Bearer token for authentication
        - Verifies HMAC-SHA256 signature for payload integrity
    """
    _verify_webhook_secret(authorization)

    # Verify payload signature
    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for job detail {payload.job_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received job detail webhook: job_id={payload.job_id}, status={payload.status}"
    )

    from melting.core.scraper_webhook_handler import (
        handle_job_detail_failure,
        handle_job_detail_result,
    )

    if payload.status == "failed":
        # Scraper failed to fetch content
        await handle_job_detail_failure(
            job_id=payload.job_id,
            error=payload.error,
        )
        return {"status": "success"}

    # Validate we have content
    if not payload.raw_content:
        await handle_job_detail_failure(
            job_id=payload.job_id,
            error="Scraper returned empty content",
        )
        app_logger.warning(f"Job detail scrape returned empty content for job {payload.job_id}")
        return {"status": "success"}

    # Check content size
    if len(payload.raw_content) > MAX_JOB_CONTENT_SIZE:
        await handle_job_detail_failure(
            job_id=payload.job_id,
            error=f"Content exceeds maximum size ({len(payload.raw_content):,} > {MAX_JOB_CONTENT_SIZE:,} bytes)",
        )
        app_logger.warning(
            f"Job detail content too large for job {payload.job_id}: "
            f"{len(payload.raw_content):,} bytes"
        )
        return {"status": "success"}

    # Extract structured data and update job
    # Note: user_id is looked up from jobs.enrichment_requested_by in the handler
    try:
        await handle_job_detail_result(
            job_id=payload.job_id,
            raw_content=payload.raw_content,
            scraper_source=payload.scraper_source,
        )
    except Exception as e:
        # Extraction failed - already marked as failed in handler
        app_logger.error(f"Job detail extraction failed for job {payload.job_id}: {e}")

    return {"status": "success"}


class GalleryResultPayload(BaseModel):
    """Payload for gallery scrape results from local scraper."""
    items: List[dict]


async def _process_gallery_results(items: List[dict]) -> None:
    """Background task to process gallery scrape results."""
    from melting.core.sourcing import sourcing_manager

    try:
        result = await sourcing_manager.process_discovered_companies(items)
        app_logger.info(
            f"Processed gallery results: {result['companies_processed']} companies, "
            f"{result['jobs_discovered']} jobs"
        )
    except Exception as e:
        app_logger.error(f"Failed to process gallery results: {e}")


@router.post("/scraper/gallery-results")
@handle_exceptions()
async def handle_gallery_results(
    payload: GalleryResultPayload,
    background_tasks: BackgroundTasks,
    authorization: str = Header(...),
):
    """
    Receive gallery scrape results from local scraper.

    Used when running scraper locally as workaround for GCE bot detection.
    Queues companies for background processing through SourcingManager.
    """
    _verify_webhook_secret(authorization)

    app_logger.info(f"Received gallery results: {len(payload.items)} items, queuing for processing")

    background_tasks.add_task(_process_gallery_results, payload.items)

    return {"status": "success", "message": f"Queued {len(payload.items)} items for processing"}


@router.post("/scraper/site-crawl-complete")
@handle_exceptions()
async def handle_site_crawl_complete(
    payload: SiteCrawlWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
):
    """
    Handle site crawl (news discovery) completion webhook.

    Called by the scraper service when a queued news discovery completes.
    Stores articles with LLM summaries and updates company status.

    Security:
        - Verifies Bearer token for authentication
        - Verifies HMAC-SHA256 signature for payload integrity
    """
    _verify_webhook_secret(authorization)

    # Verify payload signature
    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for site crawl job {payload.job_id}, "
            f"company {payload.company_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received site crawl webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    from melting.core.scraper_webhook_handler import (
        handle_news_crawl_failure,
        handle_news_crawl_result,
    )

    if payload.status == "completed":
        await handle_news_crawl_result(
            company_id=payload.company_id,
            blog_url=payload.blog_url,
            articles=[article.model_dump() for article in payload.articles],
        )
        app_logger.info(
            f"Processed news crawl for company {payload.company_id}: "
            f"{len(payload.articles)} articles"
        )
    else:
        await handle_news_crawl_failure(
            company_id=payload.company_id,
            error=payload.error,
        )
        app_logger.warning(
            f"News crawl failed for company {payload.company_id}: {payload.error}"
        )

    return {"status": "success"}
