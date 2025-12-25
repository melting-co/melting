"""
Background Worker for Job Queue

Polls the job queue and processes scrape jobs.
Delegates job fetching to job_fetcher (smart routing).
Sends results to main app via webhook with retry logic.
"""

import asyncio
import hashlib
import hmac
import json
from typing import Optional

import httpx

from core.config import config
from core.job_queue import job_queue, JobStatus
from core.jobs import fetch_jobs
from core.logging import logger
from models import WEBHOOK_API_VERSION


def _sign_payload(payload: dict, secret: str) -> str:
    """
    Generate HMAC-SHA256 signature for webhook payload.

    Args:
        payload: The JSON payload to sign
        secret: The webhook secret key

    Returns:
        Signature string in format "sha256={hex_digest}"
    """
    # Use sorted keys for consistent serialization
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(
        secret.encode(),
        payload_bytes,
        hashlib.sha256
    ).hexdigest()
    return f"sha256={signature}"


class BackgroundWorker:
    """Processes jobs from the queue with webhook delivery."""

    POLL_INTERVAL = 2.0  # seconds
    WEBHOOK_TIMEOUT = 30.0
    WEBHOOK_RETRIES = 3
    WEBHOOK_RETRY_BASE_DELAY = 5.0  # Exponential backoff base

    # Job-type specific timeouts
    JOB_TIMEOUTS = {
        "career": 180.0,   # 3 minutes for single company career scrape
        "gallery": 600.0,  # 10 minutes for gallery scrape (many companies)
    }
    DEFAULT_TIMEOUT = 180.0  # Default to 3 minutes

    def __init__(self):
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the background worker loop."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._worker_loop())
        logger.info("Background worker started")

    async def stop(self) -> None:
        """Stop the background worker gracefully."""
        from contextlib import suppress

        self._running = False
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        logger.info("Background worker stopped")

    async def _worker_loop(self) -> None:
        """Poll queue and process jobs."""
        while self._running:
            try:
                job = await job_queue.get_next_pending()

                if job:
                    await self._process_job(job)
                else:
                    await asyncio.sleep(self.POLL_INTERVAL)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker loop error: {e}", exc_info=True)
                await asyncio.sleep(self.POLL_INTERVAL)

    def _get_timeout(self, job_type: str) -> float:
        """Get timeout for a job type."""
        return self.JOB_TIMEOUTS.get(job_type, self.DEFAULT_TIMEOUT)

    async def _process_job(self, job: dict) -> None:
        """Process a single job with timeout protection."""
        job_id = job["id"]
        company_id = job["company_id"]
        job_type = job.get("job_type", "career")
        timeout = self._get_timeout(job_type)

        logger.info(f"Processing job {job_id} for company {company_id} (type={job_type}, timeout={timeout}s)")

        await job_queue.mark_processing(job_id)

        try:
            async with asyncio.timeout(timeout):
                result = await fetch_jobs(job["payload"])
                await job_queue.mark_completed(job_id, result)
                await self._send_webhook(job, result, success=True)

        except asyncio.TimeoutError:
            error_msg = f"Job timed out after {timeout} seconds"
            await job_queue.mark_failed(job_id, error_msg)
            await self._send_webhook(job, {"error": error_msg}, success=False)
            logger.error(f"Job {job_id} timed out")

        except Exception as e:
            error_msg = str(e)
            await job_queue.mark_failed(job_id, error_msg)
            await self._send_webhook(job, {"error": error_msg}, success=False)
            logger.error(f"Job {job_id} failed: {e}", exc_info=True)

    async def _send_webhook(self, job: dict, result: dict, success: bool) -> bool:
        """POST result to main app with exponential backoff retry."""
        job_id = job["id"]
        webhook_url = job["webhook_url"]
        company_id = job["company_id"]

        # Always include all fields for consistent HMAC signature verification
        # Fields must match the Pydantic model on the receiving end
        payload = {
            "webhook_api_version": WEBHOOK_API_VERSION,
            "job_id": job_id,
            "company_id": company_id,
            "status": "completed" if success else "failed",
            "jobs": result.get("jobs") if success else None,
            "career_page_url": result.get("career_page_url") if success else None,
            "ats_type": result.get("source") if success else None,  # ashby_api, lever_api, greenhouse_api, or playwright
            "error": result.get("error") if not success else None,
        }

        # Generate HMAC signature for payload verification
        signature = _sign_payload(payload, config.WEBHOOK_SECRET)

        for attempt in range(self.WEBHOOK_RETRIES):
            try:
                async with httpx.AsyncClient(timeout=self.WEBHOOK_TIMEOUT) as client:
                    response = await client.post(
                        webhook_url,
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {config.WEBHOOK_SECRET}",
                            "X-Webhook-Signature": signature,
                        },
                    )
                    response.raise_for_status()
                    await job_queue.mark_webhook_sent(job_id, sent=True)
                    logger.info(f"Webhook sent for job {job_id}")
                    return True

            except Exception as e:
                logger.warning(f"Webhook attempt {attempt + 1} failed for job {job_id}: {e}")
                if attempt < self.WEBHOOK_RETRIES - 1:
                    delay = self.WEBHOOK_RETRY_BASE_DELAY * (2 ** attempt)
                    await asyncio.sleep(delay)

        await job_queue.mark_webhook_sent(job_id, sent=False)
        logger.error(f"Webhook delivery failed for job {job_id} after {self.WEBHOOK_RETRIES} attempts")
        return False


# Singleton instance
background_worker = BackgroundWorker()
