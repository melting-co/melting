"""In-memory job queue with async worker pool and webhook delivery."""

import asyncio
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from uuid import uuid4

import httpx

from config import config
from logging_config import logger
from jobs.detail import fetch_job_content
from jobs.discover import discover_jobs

WEBHOOK_API_VERSION = "1.0"


def sanitize_error(error: Exception) -> str:
    """Convert internal errors to user-safe messages. Full error logged server-side."""
    msg = str(error)
    if "No careers page found" in msg:
        return "Could not find a careers page for this company"
    if isinstance(error, asyncio.TimeoutError) or "timed out" in msg.lower():
        return "Job discovery timed out — the site may be slow or blocking automated access"
    return "Job discovery failed — please try again"


def sign_payload(payload: dict, secret: str) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={signature}"


@dataclass
class QueuedJob:
    id: str
    job_type: str
    company_id: str
    payload: dict
    webhook_url: str


class WorkerPool:
    MAX_WORKERS = 4
    WEBHOOK_TIMEOUT = 30.0
    WEBHOOK_RETRIES = 3
    WEBHOOK_RETRY_BASE_DELAY = 5.0
    JOB_TIMEOUTS = {"career": 180.0, "job_detail": 60.0}
    DEDUP_TTL = 600.0  # 10 min — if a job hasn't completed, allow re-enqueue

    def __init__(self):
        self._queue: asyncio.Queue[QueuedJob] = asyncio.Queue()
        self._active: dict[str, tuple[str, float]] = {}  # key -> (job_id, enqueued_at)
        self._workers: list[asyncio.Task] = []

    async def start(self) -> None:
        if self._workers:
            return
        self._workers = [
            asyncio.create_task(self._worker_loop(i))
            for i in range(self.MAX_WORKERS)
        ]
        logger.info(f"Worker pool started: {self.MAX_WORKERS} workers")

    async def stop(self) -> None:
        from contextlib import suppress
        for task in self._workers:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        self._workers = []
        logger.info("Worker pool stopped")

    async def enqueue(self, job_type: str, company_id: str, payload: dict, webhook_url: str) -> dict:
        dedup_key = f"{company_id}:{job_type}"
        if dedup_key in self._active:
            job_id, enqueued_at = self._active[dedup_key]
            if time.monotonic() - enqueued_at < self.DEDUP_TTL:
                return {"job_id": job_id, "status": "queued", "is_duplicate": True}
            logger.warning(f"Dedup key {dedup_key} expired (job {job_id}) — allowing re-enqueue")

        job = QueuedJob(
            id=str(uuid4()),
            job_type=job_type,
            company_id=company_id,
            payload=payload,
            webhook_url=webhook_url,
        )
        self._active[dedup_key] = (job.id, time.monotonic())
        await self._queue.put(job)
        logger.info(f"Job {job.id} enqueued for company {company_id} (type={job_type})")
        return {"job_id": job.id, "status": "queued", "is_duplicate": False}

    def get_stats(self) -> dict:
        return {"queued": self._queue.qsize(), "active": len(self._active)}

    async def _worker_loop(self, worker_id: int) -> None:
        while True:
            job = await self._queue.get()
            timeout = self.JOB_TIMEOUTS[job.job_type]
            try:
                async with asyncio.timeout(timeout):
                    result = await self._process(job)
                await self._send_webhook(job, result, success=True)
            except asyncio.TimeoutError as e:
                logger.error(f"[worker-{worker_id}] Job {job.id} timed out after {timeout}s")
                await self._send_webhook(job, {"error": sanitize_error(e)}, success=False)
            except Exception as e:
                logger.error(f"[worker-{worker_id}] Job {job.id} failed: {e}", exc_info=True)
                await self._send_webhook(job, {"error": sanitize_error(e)}, success=False)
            finally:
                self._active.pop(f"{job.company_id}:{job.job_type}", None)
                self._queue.task_done()

    async def _process(self, job: QueuedJob) -> dict:
        if job.job_type == "career":
            discovery = await discover_jobs(
                domain=job.payload["domain"],
                company_name=job.payload["company_name"],
                career_page_url=job.payload.get("career_page_url"),
            )
            result = {
                "jobs": [j if isinstance(j, dict) else j.model_dump() for j in discovery.jobs],
                "career_page_url": discovery.career_page_url,
                "source": discovery.source,
            }
            if discovery.llm_usage:
                result["llm_usage"] = discovery.llm_usage.model_dump()
            return result
        elif job.job_type == "job_detail":
            result = await fetch_job_content(
                application_url=job.payload["application_url"],
                scraper_source=job.payload.get("scraper_source"),
            )
            result["job_id"] = job.payload["job_id"]
            return result
        else:
            raise ValueError(f"Unknown job type: {job.job_type}")

    def _build_payload(self, job: QueuedJob, result: dict, success: bool) -> dict:
        if job.job_type == "career":
            payload = {
                "webhook_api_version": WEBHOOK_API_VERSION,
                "job_id": job.id,
                "company_id": job.company_id,
                "status": "completed" if success else "failed",
                "jobs": result["jobs"] if success else None,
                "career_page_url": result.get("career_page_url") if success else None,
                "ats_type": result.get("source") if success else None,
                "error": result.get("error") if not success else None,
            }
            if success and result.get("llm_usage"):
                payload["llm_usage"] = result["llm_usage"]
            return payload
        elif job.job_type == "job_detail":
            if success:
                job_id = result["job_id"]
            else:
                job_id = job.payload["job_id"]
            return {
                "webhook_api_version": WEBHOOK_API_VERSION,
                "queue_job_id": job.id,
                "job_id": job_id,
                "status": "completed" if success else "failed",
                "raw_content": result.get("content") if success else None,
                "content_type": result.get("content_type") if success else None,
                "scraper_source": result.get("source") if success else None,
                "error": result.get("error") if not success else None,
            }

    async def _send_webhook(self, job: QueuedJob, result: dict, success: bool) -> bool:
        payload = self._build_payload(job, result, success)
        signature = sign_payload(payload, config.WEBHOOK_SECRET)

        for attempt in range(self.WEBHOOK_RETRIES):
            try:
                async with httpx.AsyncClient(timeout=self.WEBHOOK_TIMEOUT) as client:
                    response = await client.post(
                        job.webhook_url,
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {config.WEBHOOK_SECRET}",
                            "X-Webhook-Signature": signature,
                        },
                    )
                    response.raise_for_status()
                    logger.info(f"Webhook sent for job {job.id}")
                    return True
            except Exception as e:
                logger.warning(f"Webhook attempt {attempt + 1} failed for job {job.id}: {e}")
                if attempt < self.WEBHOOK_RETRIES - 1:
                    delay = self.WEBHOOK_RETRY_BASE_DELAY * (2 ** attempt)
                    await asyncio.sleep(delay)

        logger.error(f"Webhook delivery failed for job {job.id} after {self.WEBHOOK_RETRIES} attempts")
        return False


worker_pool = WorkerPool()
