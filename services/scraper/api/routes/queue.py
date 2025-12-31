"""
Job Queue Routes

Endpoints for managing async scraping jobs.
"""

import functools
import ipaddress
import os
from typing import Callable
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException

from core.infrastructure.logging import logger
from core.queue.job_queue import job_queue
from scrapers.playwright import browser_pool
from api.models import (
    QueueCareerRequest,
    QueueCareerResponse,
    QueueJobDetailRequest,
    QueueJobDetailResponse,
    QueueSiteCrawlRequest,
    QueueSiteCrawlResponse,
)
from core.models import JobType

router = APIRouter(prefix="/queue", tags=["Queue"])


# =============================================================================
# Webhook URL Validation (SSRF Prevention)
# =============================================================================


def _get_allowed_webhook_hosts() -> set:
    """
    Get the set of allowed webhook hostnames.

    Uses ALLOWED_WEBHOOK_HOSTS env var (comma-separated) with sensible defaults.
    """
    env_hosts = os.getenv("ALLOWED_WEBHOOK_HOSTS", "")
    if env_hosts:
        return {h.strip().lower() for h in env_hosts.split(",") if h.strip()}

    # Defaults for development and production
    return {
        "localhost",
        "127.0.0.1",
        "melting.live",
        "api.melting.live",
    }


def _is_valid_ip(hostname: str) -> bool:
    """Check if hostname is a valid IP address."""
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def _is_private_ip(hostname: str) -> bool:
    """Check if hostname is a private/reserved IP address."""
    ip = ipaddress.ip_address(hostname)
    return ip.is_private or ip.is_loopback or ip.is_reserved


def _validate_webhook_url(url: str) -> bool:
    """
    Validate webhook URL against allowlist to prevent SSRF attacks.

    Args:
        url: The webhook URL to validate

    Returns:
        True if URL is allowed, False otherwise
    """
    if not url:
        return False

    try:
        parsed = urlparse(url)
    except Exception:
        return False

    # Must be HTTP or HTTPS
    if parsed.scheme not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    hostname = hostname.lower()
    allowed_hosts = _get_allowed_webhook_hosts()

    # Check exact match
    if hostname in allowed_hosts:
        return True

    # Check if subdomain of allowed host
    for allowed in allowed_hosts:
        if hostname.endswith(f".{allowed}"):
            return True

    # Reject private IPs (except explicitly allowed localhost)
    if hostname not in ("localhost", "127.0.0.1"):
        if _is_valid_ip(hostname) and _is_private_ip(hostname):
            logger.warning(f"Rejected webhook URL with private IP: {hostname}")
            return False

    # Not in allowlist
    logger.warning(f"Rejected webhook URL with non-allowed host: {hostname}")
    return False


def validate_webhook_url(webhook_url_field: str = "webhook_url") -> Callable:
    """
    Decorator to validate webhook URL in request body.

    Prevents SSRF attacks by ensuring webhook URLs are in an allowlist.

    Args:
        webhook_url_field: Name of the field containing the webhook URL

    Usage:
        @router.post("/endpoint")
        @validate_webhook_url()
        async def handler(request: MyRequest):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Find the request object in kwargs
            request = kwargs.get("request")
            if request is None:
                # Check positional args
                for arg in args:
                    if hasattr(arg, webhook_url_field):
                        request = arg
                        break

            if request is not None:
                webhook_url = getattr(request, webhook_url_field, None)
                if webhook_url and not _validate_webhook_url(webhook_url):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid webhook URL. Must be an allowed host."
                    )

            return await func(*args, **kwargs)
        return wrapper
    return decorator


# =============================================================================
# Endpoints
# =============================================================================


@router.post("/career", response_model=QueueCareerResponse)
@validate_webhook_url()
async def queue_career_scrape(request: QueueCareerRequest):
    """
    Queue a career page scrape for async processing.

    Returns immediately with job_id. Results delivered via webhook.

    Request:
        {
            "company_id": "abc123",
            "domain": "stripe.com",
            "company_name": "Stripe",
            "career_page_url": "https://stripe.com/jobs",
            "webhook_url": "https://api.melting.io/api/webhooks/scraper/job-complete"
        }

    Response:
        {
            "job_id": "uuid",
            "status": "queued",
            "is_duplicate": false
        }

    Security:
        webhook_url validated against allowlist (SSRF prevention).
    """
    logger.info(f"Queueing career scrape for {request.company_name} ({request.company_id})")

    result = await job_queue.enqueue(
        job_type="career",
        company_id=request.company_id,
        payload={
            "domain": request.domain,
            "company_name": request.company_name,
            "career_page_url": request.career_page_url,
        },
        webhook_url=request.webhook_url,
    )

    return QueueCareerResponse(
        job_id=result["id"],
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.post("/job-detail", response_model=QueueJobDetailResponse)
@validate_webhook_url()
async def queue_job_detail_scrape(request: QueueJobDetailRequest):
    """
    Queue an individual job detail scrape for async processing.

    Fetches the full job description/content from the application URL.
    Returns immediately with queue_job_id. Results delivered via webhook.

    Request:
        {
            "job_id": "melting-job-uuid",
            "application_url": "https://jobs.lever.co/company/job-id",
            "scraper_source": "lever",
            "webhook_url": "https://api.melting.io/api/webhooks/scraper/job-detail-complete"
        }

    Response:
        {
            "queue_job_id": "queue-uuid",
            "job_id": "melting-job-uuid",
            "status": "queued",
            "is_duplicate": false
        }

    Security:
        webhook_url validated against allowlist (SSRF prevention).
    """
    logger.info(f"Queueing job detail scrape for job {request.job_id} ({request.application_url})")

    result = await job_queue.enqueue(
        job_type="job_detail",
        company_id=request.job_id,  # Use job_id as the "company_id" for deduplication
        payload={
            "job_id": request.job_id,
            "application_url": request.application_url,
            "scraper_source": request.scraper_source,
        },
        webhook_url=request.webhook_url,
    )

    return QueueJobDetailResponse(
        queue_job_id=result["id"],
        job_id=request.job_id,
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.post("/site-crawl", response_model=QueueSiteCrawlResponse)
@validate_webhook_url()
async def queue_site_crawl(request: QueueSiteCrawlRequest):
    """
    Queue a site crawl for company intelligence.

    Discovers and crawls company news/blog articles.
    This is a slow operation (~1-3 minutes) and runs on a separate worker.

    Request:
        {
            "company_id": "abc123",
            "domain": "linear.app",
            "webhook_url": "https://api.melting.io/api/webhooks/scraper/site-crawl-complete"
        }

    Response:
        {
            "job_id": "uuid",
            "status": "queued",
            "is_duplicate": false
        }

    Security:
        webhook_url validated against allowlist (SSRF prevention).
    """
    logger.info(f"Queueing site crawl for company {request.company_id}: {request.domain}")

    result = await job_queue.enqueue(
        job_type=JobType.SITE_CRAWL.value,
        company_id=request.company_id,
        payload={
            "domain": request.domain,
        },
        webhook_url=request.webhook_url,
    )

    return QueueSiteCrawlResponse(
        job_id=result["id"],
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.get("/jobs/{job_id}")
async def get_queue_job(job_id: str):
    """Get status and details of a queued job."""
    job = await job_queue.get_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "status": "success",
        "data": {
            "id": job["id"],
            "job_type": job["job_type"],
            "company_id": job["company_id"],
            "status": job["status"],
            "created_at": job["created_at"],
            "started_at": job["started_at"],
            "completed_at": job["completed_at"],
            "error": job["error"],
            "retry_count": job["retry_count"],
        }
    }


@router.get("/stats")
async def get_queue_stats():
    """Get job queue statistics for monitoring."""
    stats = await job_queue.get_queue_stats()

    return {
        "status": "success",
        "data": {
            "queue_stats": stats,
            "browser_concurrency": browser_pool.get_status(),
        }
    }


@router.get("/undelivered")
async def get_undelivered_results(
    since_hours: int = 24,
    company_id: str = None,
):
    """
    Get job results that weren't delivered via webhook.

    Used by main app to recover results when webhook delivery failed.
    Main app can poll this endpoint to find jobs that completed but
    whose webhooks failed, then process the results manually.

    Args:
        since_hours: Only look at jobs completed within this many hours (default: 24)
        company_id: Optional filter to specific company

    Returns:
        List of undelivered job results with full data
    """
    company_ids = [company_id] if company_id else None

    jobs = await job_queue.get_undelivered_results(
        since_hours=since_hours,
        company_ids=company_ids,
    )

    return {
        "status": "success",
        "data": {
            "count": len(jobs),
            "jobs": jobs,
        }
    }
