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

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.api.routes.companies import (
    publish_job_enrich_event,
    publish_job_scrape_event,
)
from melting.core.company_manager import company_manager
from melting.infra.logging import app_logger

router = APIRouter()

# Content size limit for job detail webhooks (100KB)
MAX_JOB_CONTENT_SIZE = 100_000


# =============================================================================
# PAYLOAD MODELS
# =============================================================================


class LLMUsagePayload(BaseModel):
    """LLM token usage from scraper."""

    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_cents: float


class ScrapeJobWebhookPayload(BaseModel):
    """Scraper service career scrape completion payload."""

    webhook_api_version: str = "2.0"
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None
    llm_usage: Optional[LLMUsagePayload] = None


class JobDetailWebhookPayload(BaseModel):
    """Scraper service job detail completion payload."""

    webhook_api_version: str = "2.0"
    queue_job_id: str  # Scraper's internal queue ID
    job_id: str  # Melting job UUID
    company_id: str  # Company UUID (from scraper-v2)
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None  # Raw job page content
    content_type: Optional[str] = None  # Content type (html, markdown, etc.)
    scraper_source: Optional[str] = None
    error: Optional[str] = None


class CompanyPayload(BaseModel):
    """Company data from Apollo for upsert."""

    name: str
    domain: str
    apollo_id: Optional[str] = None
    industry: Optional[str] = None
    employee_count: Optional[int] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    logo_url: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    # Enrichment fields stored in JSONB
    enrichment: Optional[Dict[str, Any]] = None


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
    companies: Optional[List[CompanyPayload]] = None  # Companies to upsert
    signals: List[SignalPayload]
    # Run tracking fields (optional)
    run_id: Optional[str] = None
    run_type: Optional[str] = "manual"
    client_metadata: Optional[Dict[str, Any]] = None


class CultureReviewWebhookPayload(BaseModel):
    webhook_api_version: str = "2.0"
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    culture_review: Optional[Dict[str, Any]] = None
    llm_usage: Optional[LLMUsagePayload] = None
    error: Optional[str] = None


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


def _verify_signature_from_body(body: bytes, signature: Optional[str], secret: str) -> bool:
    """
    Verify HMAC-SHA256 signature against raw request body.

    We must verify against the raw body bytes, not a re-serialized dict,
    because Pydantic parsing can transform the payload (nested models,
    exclude_unset, etc.) causing signature mismatch.
    """
    if not signature or not signature.startswith("sha256="):
        return False

    # The scraper signs: json.dumps(payload, sort_keys=True, separators=(",", ":"))
    # We need to normalize the raw body the same way
    try:
        payload_dict = json.loads(body)
        normalized = json.dumps(payload_dict, sort_keys=True, separators=(",", ":")).encode()
    except json.JSONDecodeError:
        return False

    expected = hmac.new(secret.encode(), normalized, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)


# =============================================================================
# SCRAPER WEBHOOKS
# =============================================================================


@router.post("/scraper/jobs")
@handle_exceptions
async def handle_scraper_jobs_complete(
    request: Request,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    """
    Receive career scrape results from scraper microservice.

    Called when a queued career page scrape completes.
    Updates company with discovered jobs or failure status.
    """
    _verify_webhook_secret(authorization)

    # Get raw body for signature verification (before Pydantic transforms it)
    body = await request.body()
    secret = _get_webhook_secret()
    if not _verify_signature_from_body(body, x_webhook_signature, secret):
        # Parse just enough to log the job/company IDs
        try:
            data = json.loads(body)
            app_logger.warning(
                f"Invalid webhook signature for job {data.get('job_id')}, "
                f"company {data.get('company_id')}"
            )
        except Exception:
            app_logger.warning("Invalid webhook signature (could not parse body)")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    # Now parse into Pydantic model
    payload = ScrapeJobWebhookPayload.model_validate_json(body)

    app_logger.info(
        f"Received scraper webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    success = payload.status == "completed"
    result = await company_manager.process_career_scrape_webhook(
        company_id=payload.company_id,
        success=success,
        jobs=payload.jobs,
        ats_type=payload.ats_type,
        career_page_url=payload.career_page_url,
        error=payload.error,
    )

    if success:
        app_logger.info(
            f"Career scrape completed for company {payload.company_id}: "
            f"{len(payload.jobs or [])} jobs"
        )
        if payload.llm_usage:
            from melting.core.admin_manager import admin_manager
            await admin_manager.record_scraper_llm_usage(payload.llm_usage.model_dump())
        await publish_job_scrape_event(
            payload.company_id,
            {
                "status": "success",
                "job_count": len(payload.jobs or []),
                "ats_type": payload.ats_type,
            },
        )
    else:
        app_logger.warning(
            f"Career scrape failed for company {payload.company_id}: {payload.error}"
        )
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
    request: Request,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    """
    Receive job detail scrape results from scraper microservice.

    Called when a queued job detail scrape completes.
    Extracts structured data via LLM and updates job.
    """
    _verify_webhook_secret(authorization)

    # Get raw body for signature verification (before Pydantic transforms it)
    body = await request.body()
    secret = _get_webhook_secret()
    if not _verify_signature_from_body(body, x_webhook_signature, secret):
        try:
            data = json.loads(body)
            app_logger.warning(
                f"Invalid webhook signature for job detail {data.get('queue_job_id')}, "
                f"job {data.get('job_id')}"
            )
        except Exception:
            app_logger.warning("Invalid webhook signature (could not parse body)")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    # Now parse into Pydantic model
    payload = JobDetailWebhookPayload.model_validate_json(body)

    app_logger.info(
        f"Received job detail webhook: queue_job_id={payload.queue_job_id}, "
        f"job_id={payload.job_id}, status={payload.status}"
    )

    # Content size check — treat oversized content as failure
    success = payload.status == "completed"
    error = payload.error
    raw_content = payload.raw_content
    if success and raw_content and len(raw_content) > MAX_JOB_CONTENT_SIZE:
        app_logger.warning(
            f"Job detail content too large for job {payload.job_id}: "
            f"{len(raw_content)} bytes"
        )
        success = False
        error = "Job content too large to process"

    result = await company_manager.process_job_enrichment_webhook(
        job_id=payload.job_id,
        success=success,
        raw_content=raw_content,
        scraper_source=payload.scraper_source,
        error=error,
    )

    if success:
        app_logger.info(f"Job detail enrichment completed for job {payload.job_id}")
        await publish_job_enrich_event(payload.job_id, result)
    else:
        app_logger.warning(
            f"Job detail scrape failed for job {payload.job_id}: {error}"
        )
        await publish_job_enrich_event(
            payload.job_id,
            {"status": "failed", "error": error or "Job enrichment failed"},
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

    Upserts companies from Apollo data, then inserts signals with company links.
    """
    from melting.core.signals_manager import signals_manager

    _verify_webhook_secret(authorization)

    app_logger.info(
        f"Signals webhook: source={payload.source}, "
        f"companies={len(payload.companies or [])}, signals={len(payload.signals)}"
    )

    # Upsert companies and build domain->company_id mapping
    domain_to_company_id: Dict[str, str] = {}
    companies_created = 0

    if payload.companies:
        companies_data = [
            {
                "name": c.name,
                "domain": c.domain,
                "apollo_id": c.apollo_id,
                "industry": c.industry,
                "employee_count": c.employee_count,
                "city": c.city,
                "state": c.state,
                "country": c.country,
                "logo_url": c.logo_url,
                "website": c.website,
                "description": c.description,
                "enrichment": c.enrichment,
            }
            for c in payload.companies
        ]
        domain_to_company_id, companies_created = await signals_manager.bulk_upsert_companies(
            companies_data
        )
        app_logger.info(f"Upserted {len(payload.companies)} companies ({companies_created} new)")

    # Convert signals to dicts with company_id attached
    signals = []
    for s in payload.signals:
        signal_dict: Dict[str, Any] = {
            "company_name": s.company_name,
            "company_domain": s.company_domain,
            "category": s.category,
            "signal_type": s.signal_type,
            "source_url": s.source_url,
            "title": s.title,
            "signal_date": s.signal_date,
            "data": s.data,
        }
        if s.company_domain:
            company_id = domain_to_company_id.get(s.company_domain.lower())
            if company_id:
                signal_dict["company_id"] = company_id
        signals.append(signal_dict)

    result = await signals_manager.receive_signals(
        source=payload.source,
        signals=signals,
        run_id=payload.run_id,
        run_type=payload.run_type or "manual",
        client_metadata=payload.client_metadata,
    )

    app_logger.info(
        f"Signals from {payload.source}: {result.inserted} inserted, "
        f"{result.duplicates_skipped} duplicates"
    )

    response: Dict[str, Any] = {
        "status": result.status,
        "inserted": result.inserted,
        "duplicates_skipped": result.duplicates_skipped,
        "companies_upserted": len(payload.companies or []),
        "companies_created": companies_created,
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


@router.get("/companies/export")
@handle_exceptions
async def handle_companies_export(
    authorization: str = Header(...),
) -> Dict[str, Any]:
    """
    Export all companies for local cache sync.

    Used by local signal scraper to build company cache for offline resolution.
    Returns full Apollo enrichment data for each company.
    """
    from melting.core.signals_manager import signals_manager

    _verify_webhook_secret(authorization)

    app_logger.info("Exporting companies for local cache sync")

    companies = await signals_manager.export_companies_for_cache()

    app_logger.info(f"Exported {len(companies)} companies")

    return {
        "status": "success",
        "count": len(companies),
        "companies": companies,
    }


@router.post("/culture-review/refresh")
@handle_exceptions
async def refresh_culture_reviews(
    authorization: str = Header(...),
) -> Dict[str, Any]:
    _verify_webhook_secret(authorization)

    queued_count = await company_manager.refresh_culture_reviews()

    return {
        "status": "success",
        "data": {"queued_count": queued_count},
    }


@router.post("/scraper/culture-review")
@handle_exceptions
async def handle_scraper_culture_review(
    request: Request,
    authorization: str = Header(...),
    x_webhook_signature: Optional[str] = Header(None, alias="X-Webhook-Signature"),
) -> Dict[str, Any]:
    _verify_webhook_secret(authorization)

    body = await request.body()
    secret = _get_webhook_secret()
    if not _verify_signature_from_body(body, x_webhook_signature, secret):
        app_logger.warning("Invalid webhook signature for culture review webhook")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = CultureReviewWebhookPayload.model_validate_json(body)

    app_logger.info(
        f"Received culture review webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    success = payload.status == "completed"
    result = await company_manager.process_culture_review_webhook(
        company_id=payload.company_id,
        success=success,
        culture_review=payload.culture_review,
        error=payload.error,
    )

    if success and payload.llm_usage:
        from melting.core.admin_manager import admin_manager
        await admin_manager.record_scraper_llm_usage(payload.llm_usage.model_dump())

    return {"status": "success", "data": result.model_dump(exclude_none=True)}


