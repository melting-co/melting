"""
Internal API Routes - V2

Microservice callbacks for scraper results. Not user-facing.

Security: Validates Bearer token (SCRAPER_WEBHOOK_SECRET) and HMAC signature.
"""

import hashlib
import hmac
import json
import os
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.api.routes.companies import (
    publish_job_enrich_event,
    publish_job_scrape_event,
    publish_news_event,
)
from melting.core.company_manager import company_manager
from melting.infra.logging import app_logger

router = APIRouter()

# Content size limit for job detail webhooks (100KB)
MAX_JOB_CONTENT_SIZE = 100_000


# =============================================================================
# PAYLOAD MODELS
# =============================================================================


class ScrapeJobWebhookPayload(BaseModel):
    """Scraper service career scrape completion payload."""

    webhook_api_version: str = "1.0"
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None


class JobDetailWebhookPayload(BaseModel):
    """Scraper service job detail completion payload."""

    webhook_api_version: str = "1.0"
    queue_job_id: str  # Scraper's internal queue ID
    job_id: str  # Melting job UUID
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None  # Raw job page content
    content_type: Optional[str] = None  # Content type (html, markdown, etc.)
    scraper_source: Optional[str] = None
    error: Optional[str] = None


class NewsArticlePayload(BaseModel):
    """Discovered article in site crawl payload."""

    url: str
    title: str
    content_preview: str  # First 500 chars
    published_date: Optional[str] = None


class SiteCrawlWebhookPayload(BaseModel):
    """Scraper service news discovery payload."""

    webhook_api_version: str = "1.0"
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    blog_url: Optional[str] = None
    articles: List[NewsArticlePayload] = []
    error: Optional[str] = None


class SignalPayload(BaseModel):
    """Single signal from scraper."""

    company_name: str
    company_domain: Optional[str] = None
    category: str  # company_funding, company_hiring
    signal_type: str  # funding, hiring, news
    source_url: str
    title: str
    signal_date: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


class SignalsWebhookPayload(BaseModel):
    """Payload for signals webhook."""

    source: str  # techcrunch, builtin_nyc, yc, venturefizz, startups_gallery
    signals: List[SignalPayload]
    # Run tracking fields (optional)
    run_id: Optional[str] = None
    run_type: Optional[str] = "manual"
    client_metadata: Optional[Dict[str, Any]] = None


class ProcessSignalsPayload(BaseModel):
    """Payload for process endpoint."""

    run_id: Optional[str] = None


# =============================================================================
# SECURITY HELPERS
# =============================================================================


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


def _verify_signature(payload: dict, signature: Optional[str], secret: str) -> bool:
    """Verify HMAC-SHA256 signature of webhook payload."""
    if not signature or not signature.startswith("sha256="):
        return False

    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()

    return hmac.compare_digest(f"sha256={expected}", signature)


# =============================================================================
# SCRAPER WEBHOOKS
# =============================================================================


@router.post("/scraper/jobs")
@handle_exceptions
async def handle_scraper_jobs_complete(
    payload: ScrapeJobWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    """
    Receive career scrape results from scraper microservice.

    Called when a queued career page scrape completes.
    Updates company with discovered jobs or failure status.
    """
    _verify_webhook_secret(authorization)

    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for job {payload.job_id}, company {payload.company_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received scraper webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    if payload.status == "completed":
        result = await company_manager.process_career_scrape_result(
            company_id=payload.company_id,
            jobs=payload.jobs,
            ats_type=payload.ats_type,
            career_page_url=payload.career_page_url,
        )
        app_logger.info(
            f"Career scrape completed for company {payload.company_id}: "
            f"{len(payload.jobs or [])} jobs"
        )
        # Publish SSE event for frontend
        await publish_job_scrape_event(
            payload.company_id,
            {
                "status": "success",
                "job_count": len(payload.jobs or []),
                "ats_type": payload.ats_type,
            },
        )
    else:
        result = await company_manager.process_career_scrape_failure(
            company_id=payload.company_id,
            error=payload.error,
        )
        app_logger.warning(
            f"Career scrape failed for company {payload.company_id}: {payload.error}"
        )
        # Publish SSE failure event for frontend
        await publish_job_scrape_event(
            payload.company_id,
            {
                "status": "failed",
                "error": payload.error or "Job discovery failed",
            },
        )

    return {"status": "success", "data": result}


@router.post("/scraper/job-detail")
@handle_exceptions
async def handle_scraper_job_detail_complete(
    payload: JobDetailWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    """
    Receive job detail scrape results from scraper microservice.

    Called when a queued job detail scrape completes.
    Extracts structured data via LLM and updates job.
    """
    _verify_webhook_secret(authorization)

    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for job detail {payload.queue_job_id}, "
            f"job {payload.job_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received job detail webhook: queue_job_id={payload.queue_job_id}, "
        f"job_id={payload.job_id}, status={payload.status}"
    )

    if payload.status == "completed":
        # Validate content size
        if payload.raw_content and len(payload.raw_content) > MAX_JOB_CONTENT_SIZE:
            app_logger.warning(
                f"Job detail content too large for job {payload.job_id}: "
                f"{len(payload.raw_content)} bytes"
            )
            result = await company_manager.process_job_enrichment_failure(
                job_id=payload.job_id,
                error="Job content too large to process",
            )
            await publish_job_enrich_event(
                payload.job_id,
                {"status": "failed", "error": "Job content too large to process"},
            )
        else:
            result = await company_manager.process_job_enrichment_result(
                job_id=payload.job_id,
                raw_content=payload.raw_content or "",
                scraper_source=payload.scraper_source,
            )
            app_logger.info(f"Job detail enrichment completed for job {payload.job_id}")
            # result already contains {status, job} - pass it directly
            await publish_job_enrich_event(payload.job_id, result)
    else:
        result = await company_manager.process_job_enrichment_failure(
            job_id=payload.job_id,
            error=payload.error,
        )
        app_logger.warning(
            f"Job detail scrape failed for job {payload.job_id}: {payload.error}"
        )
        await publish_job_enrich_event(
            payload.job_id,
            {"status": "failed", "error": payload.error or "Job enrichment failed"},
        )

    return {"status": "success", "data": result}


@router.post("/scraper/news")
@handle_exceptions
async def handle_scraper_news_complete(
    payload: SiteCrawlWebhookPayload,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    """
    Receive news discovery results from scraper microservice.

    Called when a queued site crawl completes.
    Stores discovered articles and updates company status.
    """
    _verify_webhook_secret(authorization)

    secret = _get_webhook_secret()
    if not _verify_signature(payload.model_dump(), x_webhook_signature, secret):
        app_logger.warning(
            f"Invalid webhook signature for site crawl {payload.job_id}, "
            f"company {payload.company_id}"
        )
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    app_logger.info(
        f"Received site crawl webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    if payload.status == "completed":
        # Convert payload articles to dicts for company_manager
        articles = [
            {
                "url": a.url,
                "title": a.title,
                "content_preview": a.content_preview,
                "published_date": a.published_date,
            }
            for a in payload.articles
        ]
        result = await company_manager.process_news_crawl_result(
            company_id=payload.company_id,
            articles=articles,
            blog_url=payload.blog_url,
        )
        app_logger.info(
            f"News crawl completed for company {payload.company_id}: "
            f"{len(payload.articles)} articles"
        )
        await publish_news_event(
            payload.company_id,
            {
                "status": "success",
                "article_count": len(payload.articles),
                "blog_url": payload.blog_url,
            },
        )
    else:
        result = await company_manager.process_news_crawl_failure(
            company_id=payload.company_id,
            error=payload.error,
        )
        app_logger.warning(
            f"News crawl failed for company {payload.company_id}: {payload.error}"
        )
        await publish_news_event(
            payload.company_id,
            {"status": "failed", "error": payload.error or "News discovery failed"},
        )

    return {"status": "success", "data": result}


# =============================================================================
# SIGNALS WEBHOOK
# =============================================================================


@router.post("/signals")
@handle_exceptions
async def handle_signals_webhook(
    payload: SignalsWebhookPayload,
    authorization: str = Header(...),
) -> Dict[str, Any]:
    """
    Receive signals from local scraper pipeline.

    Called by local/signals/upload.py when new funding/hiring signals
    are discovered from TechCrunch, BuiltIn, YC, VentureFizz, etc.
    """
    from melting.core.signals_manager import signals_manager

    _verify_webhook_secret(authorization)

    app_logger.info(
        f"Received signals webhook: source={payload.source}, "
        f"count={len(payload.signals)}"
    )

    # Convert payload signals to dicts
    signals = [
        {
            "company_name": s.company_name,
            "company_domain": s.company_domain,
            "category": s.category,
            "signal_type": s.signal_type,
            "source_url": s.source_url,
            "title": s.title,
            "signal_date": s.signal_date,
            "data": s.data,
        }
        for s in payload.signals
    ]

    result = await signals_manager.receive_signals(
        source=payload.source,
        signals=signals,
        run_id=payload.run_id,
        run_type=payload.run_type or "manual",
        client_metadata=payload.client_metadata,
    )

    app_logger.info(
        f"Signals received from {payload.source}: "
        f"{result.inserted} inserted, {result.duplicates_skipped} duplicates"
    )

    response: Dict[str, Any] = {
        "status": result.status,
        "inserted": result.inserted,
        "duplicates_skipped": result.duplicates_skipped,
    }
    if payload.run_id:
        response["run_id"] = payload.run_id

    return response


@router.post("/signals/process")
@handle_exceptions
async def handle_signals_process(
    payload: Optional[ProcessSignalsPayload] = None,
    authorization: str = Header(...),
) -> Dict[str, Any]:
    """
    Trigger processing of uploaded signals.

    Called by local/signals/pipeline.py after uploading signals.
    Matches signals to existing companies. Unlinked signals can be
    manually linked by users via "Find company" in UI.
    """
    from melting.core.signals_manager import signals_manager

    _verify_webhook_secret(authorization)

    run_id = payload.run_id if payload else None
    app_logger.info(f"Processing signals via internal webhook (run_id={run_id})")

    result = await signals_manager.process_signals(run_id=run_id)

    app_logger.info(
        f"Signal processing complete: {result.processed} processed, "
        f"{result.linked} linked, {result.unlinked} unlinked"
    )

    response: Dict[str, Any] = {
        "status": result.status,
        "processed": result.processed,
        "linked": result.linked,
        "unlinked": result.unlinked,
        "failed": result.failed,
        "errors": result.errors,
    }
    if run_id:
        response["run_id"] = run_id

    return response


@router.get("/signals/stats")
@handle_exceptions
async def handle_signals_stats(
    authorization: str = Header(...),
) -> Dict[str, Any]:
    """
    Get signal processing statistics.

    Returns counts of total, processed, linked signals.
    """
    from melting.core.signals_manager import signals_manager

    _verify_webhook_secret(authorization)

    stats = await signals_manager.get_stats()

    return {
        "status": "success",
        "data": stats,
    }


