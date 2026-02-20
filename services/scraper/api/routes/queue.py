"""Job Queue Routes — endpoints for managing async scraping jobs."""

import functools
import ipaddress
import os
from typing import Callable
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException

from core.infrastructure.logging import logger
from worker import worker_pool
from browser import browser_pool
from api.models import (
    QueueCareerRequest,
    QueueCareerResponse,
    QueueJobDetailRequest,
    QueueJobDetailResponse,
)

router = APIRouter(prefix="/queue", tags=["Queue"])


def _get_allowed_webhook_hosts() -> set:
    env_hosts = os.getenv("ALLOWED_WEBHOOK_HOSTS", "")
    if env_hosts:
        return {h.strip().lower() for h in env_hosts.split(",") if h.strip()}

    return {
        "localhost",
        "127.0.0.1",
        "melting.live",
        "api.melting.live",
    }


def _is_valid_ip(hostname: str) -> bool:
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def _is_private_ip(hostname: str) -> bool:
    ip = ipaddress.ip_address(hostname)
    return ip.is_private or ip.is_loopback or ip.is_reserved


def _validate_webhook_url(url: str) -> bool:
    if not url:
        return False

    try:
        parsed = urlparse(url)
    except Exception:
        return False

    if parsed.scheme not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    hostname = hostname.lower()
    allowed_hosts = _get_allowed_webhook_hosts()

    if hostname in allowed_hosts:
        return True

    for allowed in allowed_hosts:
        if hostname.endswith(f".{allowed}"):
            return True

    if hostname not in ("localhost", "127.0.0.1"):
        if _is_valid_ip(hostname) and _is_private_ip(hostname):
            logger.warning(f"Rejected webhook URL with private IP: {hostname}")
            return False

    logger.warning(f"Rejected webhook URL with non-allowed host: {hostname}")
    return False


def validate_webhook_url(webhook_url_field: str = "webhook_url") -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            request = kwargs.get("request")
            if request is None:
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


@router.post("/career", response_model=QueueCareerResponse)
@validate_webhook_url()
async def queue_career_scrape(request: QueueCareerRequest):
    """Queue a career page scrape for async processing. Results delivered via webhook."""
    logger.info(f"Queueing career scrape for {request.company_name} ({request.company_id})")

    result = await worker_pool.enqueue(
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
        job_id=result["job_id"],
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.post("/job-detail", response_model=QueueJobDetailResponse)
@validate_webhook_url()
async def queue_job_detail_scrape(request: QueueJobDetailRequest):
    """Queue a job detail scrape for async processing. Results delivered via webhook."""
    logger.info(f"Queueing job detail scrape for job {request.job_id} ({request.application_url})")

    result = await worker_pool.enqueue(
        job_type="job_detail",
        company_id=request.job_id,
        payload={
            "job_id": request.job_id,
            "application_url": request.application_url,
            "scraper_source": request.scraper_source,
        },
        webhook_url=request.webhook_url,
    )

    return QueueJobDetailResponse(
        queue_job_id=result["job_id"],
        job_id=request.job_id,
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.get("/stats")
async def get_queue_stats():
    """Get job queue statistics for monitoring."""
    return {
        "status": "success",
        "data": {
            "queue_stats": worker_pool.get_stats(),
            "browser_concurrency": browser_pool.get_status(),
        }
    }
