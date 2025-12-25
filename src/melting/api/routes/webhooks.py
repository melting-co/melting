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

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.infrastructure.logging import app_logger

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
