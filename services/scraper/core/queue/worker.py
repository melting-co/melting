"""
Background Worker for Job Queue

Polls the job queue and processes scrape jobs.
Delegates job fetching to job_fetcher (smart routing).
Sends results to main app via webhook with retry logic.

Worker Architecture:
- Fast worker: Processes career and job_detail scrapes (~30-60s each)
- Slow worker: Processes site_crawl and gallery jobs (~2-10min each)

This separation ensures slow intel crawls don't block time-sensitive career scrapes.
"""

import asyncio
import hashlib
import hmac
import json
from typing import Optional

import httpx

from core.infrastructure.config import config
from core.infrastructure.logging import logger
from core.job_fetching import fetch_company_jobs, fetch_job_content
from core.queue.job_queue import job_queue
from api.models import WEBHOOK_API_VERSION
from core.models import JobType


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
    """
    Processes jobs from the queue with webhook delivery.

    Uses parallel worker loops to fully utilize resources:
    - Fast workers (4x): career and job_detail - matches browser pool size
    - Slow workers (2x): site_crawl and gallery - matches site_crawl semaphore

    Race conditions are prevented by atomic job claiming in job_queue.get_next_pending().
    """

    FAST_POLL_INTERVAL = 2.0  # seconds
    SLOW_POLL_INTERVAL = 5.0  # seconds
    WEBHOOK_TIMEOUT = 30.0
    WEBHOOK_RETRIES = 3
    WEBHOOK_RETRY_BASE_DELAY = 5.0  # Exponential backoff base

    # Job-type specific timeouts
    JOB_TIMEOUTS = {
        "career": 180.0,      # 3 minutes for single company career scrape
        "gallery": 600.0,     # 10 minutes for gallery scrape (many companies)
        "job_detail": 60.0,   # 60 seconds for individual job detail fetch
        "site_crawl": 420.0,  # 7 minutes for site crawl (typically 2-5 min)
    }
    DEFAULT_TIMEOUT = 180.0  # Default to 3 minutes

    # Job type groups for worker routing
    FAST_JOB_TYPES = [JobType.CAREER.value, JobType.JOB_DETAIL.value]
    SLOW_JOB_TYPES = [JobType.SITE_CRAWL.value, JobType.GALLERY.value]

    # Worker counts - match resource limits
    FAST_WORKER_COUNT = 4  # Matches MAX_CONCURRENT_BROWSERS
    SLOW_WORKER_COUNT = 2  # Matches MAX_CONCURRENT_SITE_CRAWLS

    def __init__(self):
        self._running = False
        self._fast_tasks: list[asyncio.Task] = []
        self._slow_tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        """Start all worker loops."""
        if self._running:
            return

        self._running = True

        # Start fast workers (for career + job_detail)
        self._fast_tasks = [
            asyncio.create_task(self._fast_worker_loop(worker_id=i))
            for i in range(self.FAST_WORKER_COUNT)
        ]

        # Start slow workers (for site_crawl + gallery)
        self._slow_tasks = [
            asyncio.create_task(self._slow_worker_loop(worker_id=i))
            for i in range(self.SLOW_WORKER_COUNT)
        ]

        logger.info(
            f"Background workers started: {self.FAST_WORKER_COUNT} fast, "
            f"{self.SLOW_WORKER_COUNT} slow"
        )

    async def stop(self) -> None:
        """Stop all worker loops gracefully."""
        from contextlib import suppress

        self._running = False

        all_tasks = self._fast_tasks + self._slow_tasks
        for task in all_tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

        self._fast_tasks = []
        self._slow_tasks = []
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
                    await asyncio.sleep(self.FAST_POLL_INTERVAL)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Fast worker {worker_id} error: {e}", exc_info=True)
                await asyncio.sleep(self.FAST_POLL_INTERVAL)

    async def _slow_worker_loop(self, worker_id: int) -> None:
        """Poll queue for slow jobs (site_crawl, gallery)."""
        while self._running:
            try:
                # get_next_pending atomically claims the job (sets status=processing)
                job = await job_queue.get_next_pending(job_types=self.SLOW_JOB_TYPES)

                if job:
                    await self._process_job(job, worker_id=f"slow-{worker_id}")
                else:
                    await asyncio.sleep(self.SLOW_POLL_INTERVAL)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Slow worker {worker_id} error: {e}", exc_info=True)
                await asyncio.sleep(self.SLOW_POLL_INTERVAL)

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
                if job_type == JobType.JOB_DETAIL.value:
                    result = await self._process_job_detail(job)
                elif job_type == JobType.SITE_CRAWL.value:
                    result = await self._process_site_crawl(job)
                else:
                    # career and gallery jobs use fetch_company_jobs
                    result = await fetch_company_jobs(job["payload"])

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

    async def _process_site_crawl(self, job: dict) -> dict:
        """
        Process a site_crawl job type (news/blog discovery).

        Discovers the company blog and extracts recent articles.
        """
        from scrapers.company_news import crawl_news

        payload = job["payload"]
        company_id = job["company_id"]
        domain = payload["domain"]

        # Run the news crawl
        result = await crawl_news(domain, company_id)

        # Convert to dict for storage and webhook
        return {
            "company_id": result.company_id,
            "status": result.status,
            "blog_url": result.blog_url,
            "articles": [article.model_dump() for article in result.articles],
            "error": result.error,
        }

    async def _send_webhook(self, job: dict, result: dict, success: bool) -> bool:
        """POST result to main app with exponential backoff retry."""
        queue_job_id = job["id"]
        webhook_url = job["webhook_url"]
        job_type = job["job_type"]

        # Build payload based on job type
        if job_type == JobType.JOB_DETAIL.value:
            payload = self._build_job_detail_payload(queue_job_id, job, result, success)
        elif job_type == JobType.SITE_CRAWL.value:
            payload = self._build_site_crawl_payload(queue_job_id, job, result, success)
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

    def _build_site_crawl_payload(
        self, queue_job_id: str, job: dict, result: dict, success: bool
    ) -> dict:
        """Build webhook payload for site_crawl jobs (news discovery)."""
        company_id = job["company_id"]

        return {
            "webhook_api_version": WEBHOOK_API_VERSION,
            "job_id": queue_job_id,
            "company_id": company_id,
            "status": "completed" if success else "failed",
            "blog_url": result.get("blog_url") if success else None,
            "articles": result.get("articles", []) if success else [],
            "error": result.get("error") if not success else None,
        }


# Singleton instance
background_worker = BackgroundWorker()
