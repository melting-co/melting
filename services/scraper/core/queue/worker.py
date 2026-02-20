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

from core.infrastructure.config import config
from core.infrastructure.logging import logger
from core.job_fetching import fetch_job_content
from core.queue.job_queue import job_queue
from jobs.discover import discover_jobs
from api.models import WEBHOOK_API_VERSION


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

    POLL_INTERVAL = 2.0
    WEBHOOK_TIMEOUT = 30.0
    WEBHOOK_RETRIES = 3
    WEBHOOK_RETRY_BASE_DELAY = 5.0  # Exponential backoff base

    JOB_TIMEOUTS = {
        "career": 180.0,
        "job_detail": 60.0,
    }
    DEFAULT_TIMEOUT = 180.0

    FAST_JOB_TYPES = ["career", "job_detail"]
    FAST_WORKER_COUNT = 4

    def __init__(self):
        self._running = False
        self._fast_tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        """Start all worker loops."""
        if self._running:
            return

        self._running = True

        self._fast_tasks = [
            asyncio.create_task(self._fast_worker_loop(worker_id=i))
            for i in range(self.FAST_WORKER_COUNT)
        ]

        logger.info(f"Background workers started: {self.FAST_WORKER_COUNT} workers")

    async def stop(self) -> None:
        """Stop all worker loops gracefully."""
        from contextlib import suppress

        self._running = False

        for task in self._fast_tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

        self._fast_tasks = []
        logger.info("Background workers stopped")

    async def _fast_worker_loop(self, worker_id: int) -> None:
        """Poll queue for fast jobs (career, job_detail)."""
        while self._running:
            try:
                # get_next_pending atomically claims the job (sets status=processing)
                job = await job_queue.get_next_pending(job_types=self.FAST_JOB_TYPES)

                if job:
                    await self._process_job(job, worker_id=f"fast-{worker_id}")
                else:
                    await asyncio.sleep(self.POLL_INTERVAL)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Fast worker {worker_id} error: {e}", exc_info=True)
                await asyncio.sleep(self.POLL_INTERVAL)

    def _get_timeout(self, job_type: str) -> float:
        """Get timeout for a job type."""
        return self.JOB_TIMEOUTS.get(job_type, self.DEFAULT_TIMEOUT)

    async def _process_job(self, job: dict, worker_id: str = "unknown") -> None:
        """Process a single job with timeout protection."""
        job_id = job["id"]
        company_id = job["company_id"]
        job_type = job["job_type"]
        timeout = self._get_timeout(job_type)

        logger.info(
            f"[{worker_id}] Processing job {job_id} for company {company_id} "
            f"(type={job_type}, timeout={timeout}s)"
        )

        # Note: job is already marked as 'processing' by get_next_pending()
        # which atomically claims the job to prevent race conditions

        try:
            async with asyncio.timeout(timeout):
                if job_type == "job_detail":
                    result = await self._process_job_detail(job)
                else:
                    payload = job["payload"]
                    discovery = await discover_jobs(
                        domain=payload["domain"],
                        company_name=payload["company_name"],
                        career_page_url=payload.get("career_page_url"),
                    )
                    result = {
                        "jobs": [j.model_dump() for j in discovery.jobs],
                        "career_page_url": discovery.career_page_url,
                        "source": discovery.source,
                    }

                await job_queue.mark_completed(job_id, result)
                await self._send_webhook(job, result, success=True)

        except asyncio.TimeoutError:
            error_msg = f"Job timed out after {timeout} seconds"
            await job_queue.mark_failed(job_id, error_msg)
            await self._send_webhook(job, {"error": error_msg}, success=False)
            logger.error(f"[{worker_id}] Job {job_id} timed out after {timeout}s")

        except Exception as e:
            error_msg = str(e)
            await job_queue.mark_failed(job_id, error_msg)
            await self._send_webhook(job, {"error": error_msg}, success=False)
            logger.error(f"[{worker_id}] Job {job_id} failed: {e}", exc_info=True)

    async def _process_job_detail(self, job: dict) -> dict:
        """Process a job_detail job type."""
        payload = job["payload"]
        application_url = payload["application_url"]
        scraper_source = payload.get("scraper_source")

        result = await fetch_job_content(application_url, scraper_source)

        # Add passthrough field for webhook
        result["job_id"] = payload["job_id"]

        return result

    async def _send_webhook(self, job: dict, result: dict, success: bool) -> bool:
        """POST result to main app with exponential backoff retry."""
        queue_job_id = job["id"]
        webhook_url = job["webhook_url"]
        job_type = job["job_type"]

        if job_type == "job_detail":
            payload = self._build_job_detail_payload(queue_job_id, job, result, success)
        else:
            payload = self._build_career_payload(queue_job_id, job["company_id"], result, success)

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
                    await job_queue.mark_webhook_sent(queue_job_id, sent=True)
                    logger.info(f"Webhook sent for job {queue_job_id}")
                    return True

            except Exception as e:
                logger.warning(f"Webhook attempt {attempt + 1} failed for job {queue_job_id}: {e}")
                if attempt < self.WEBHOOK_RETRIES - 1:
                    delay = self.WEBHOOK_RETRY_BASE_DELAY * (2 ** attempt)
                    await asyncio.sleep(delay)

        await job_queue.mark_webhook_sent(queue_job_id, sent=False)
        logger.error(f"Webhook delivery failed for job {queue_job_id} after {self.WEBHOOK_RETRIES} attempts")
        return False

    def _build_career_payload(
        self, queue_job_id: str, company_id: str, result: dict, success: bool
    ) -> dict:
        """Build webhook payload for career scrape jobs."""
        return {
            "webhook_api_version": WEBHOOK_API_VERSION,
            "job_id": queue_job_id,
            "company_id": company_id,
            "status": "completed" if success else "failed",
            "jobs": result["jobs"] if success else None,
            "career_page_url": result["career_page_url"] if success else None,
            "ats_type": result["source"] if success else None,
            "error": result["error"] if not success else None,
        }

    def _build_job_detail_payload(
        self, queue_job_id: str, job: dict, result: dict, success: bool
    ) -> dict:
        """Build webhook payload for job_detail scrape jobs."""
        # On success, job_id is in result (added by _process_job_detail)
        # On failure, get it from the original job payload
        if success:
            job_id = result["job_id"]
        else:
            payload = job.get("payload", {})
            job_id = payload.get("job_id", "")

        return {
            "webhook_api_version": WEBHOOK_API_VERSION,
            "queue_job_id": queue_job_id,
            "job_id": job_id,
            "status": "completed" if success else "failed",
            "raw_content": result["content"] if success else None,
            "content_type": result["content_type"] if success else None,
            "scraper_source": result["source"] if success else None,
            "error": result["error"] if not success else None,
        }


# Singleton instance
background_worker = BackgroundWorker()
