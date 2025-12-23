"""
Webhook endpoints for receiving callbacks from microservices.

These endpoints are called by external services (like the scraper) to deliver
async results back to the main application.
"""

import hmac
import os
from typing import List, Literal, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.infrastructure.logging import app_logger

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])


class ScrapeJobWebhookPayload(BaseModel):
    """Payload sent by scraper service when job completes."""
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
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


@router.post("/scraper/job-complete")
@handle_exceptions()
async def handle_scraper_job_complete(
    payload: ScrapeJobWebhookPayload,
    authorization: str = Header(...),
):
    """
    Handle scraper job completion webhook.

    Called by the scraper service when a queued career scrape completes.
    Updates company with scraped jobs or failure status.
    """
    _verify_webhook_secret(authorization)

    app_logger.info(
        f"Received scraper webhook: job_id={payload.job_id}, "
        f"company_id={payload.company_id}, status={payload.status}"
    )

    from melting.core.company.company_manager import company_manager

    if payload.status == "completed":
        await company_manager.process_career_scrape_result(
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
        await company_manager.handle_career_scrape_failure(
            company_id=payload.company_id,
            error=payload.error,
        )
        app_logger.warning(
            f"Career scrape failed for company {payload.company_id}: {payload.error}"
        )

    return {"status": "success"}
