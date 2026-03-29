"""Worker pool with graceful shutdown."""

import asyncio
import time
from typing import Dict, List, Optional, Tuple

from src.config import config
from src.discovery.router import discover_jobs
from src.jobs import fetch_job_content
from src.logging_config import service_logger

from .models import EnqueueResult, QueuedJob
from .webhook import send_webhook


class WorkerPool:
    """Manages job queue with worker tasks and graceful shutdown."""

    DEDUP_TTL = 600.0  # 10 minutes

    def __init__(self):
        self._queue: asyncio.Queue[QueuedJob] = asyncio.Queue()
        self._active: Dict[str, Tuple[str, float]] = {}  # dedup_key -> (job_id, enqueued_at)
        self._workers: List[asyncio.Task] = []
        self._shutdown_event = asyncio.Event()

    async def start(self) -> None:
        self._workers = [
            asyncio.create_task(self._worker_loop(i))
            for i in range(config.MAX_WORKERS)
        ]
        service_logger.info(f"Worker pool started ({config.MAX_WORKERS} workers)")

    async def shutdown(self, timeout: float = 300.0) -> None:
        """Graceful shutdown — drain queue completely."""
        service_logger.info("Worker pool shutting down, draining queue...")
        self._shutdown_event.set()

        try:
            await asyncio.wait_for(self._queue.join(), timeout=timeout)
            service_logger.info("Queue drained successfully")
        except asyncio.TimeoutError:
            service_logger.warning(f"Queue not drained after {timeout}s, forcing shutdown")

        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        service_logger.info("Worker pool stopped")

    def get_stats(self) -> dict:
        """Get queue statistics."""
        return {
            "queue_size": self._queue.qsize(),
            "active_jobs": len(self._active),
            "workers": len(self._workers),
        }

    async def enqueue(self, job: QueuedJob) -> EnqueueResult:
        """Add job to queue with deduplication."""
        dedup_key = f"{job.company_id}:{job.job_type}"

        # Check dedup
        if dedup_key in self._active:
            existing_job_id, enqueued_at = self._active[dedup_key]
            if time.monotonic() - enqueued_at < self.DEDUP_TTL:
                service_logger.info(f"Duplicate job skipped: {dedup_key}")
                return EnqueueResult(job_id=existing_job_id, is_duplicate=True)

        # Enqueue
        self._active[dedup_key] = (job.id, time.monotonic())
        await self._queue.put(job)
        service_logger.info(f"Job enqueued: {job.id} ({job.company_id})")
        return EnqueueResult(job_id=job.id, is_duplicate=False)

    async def _worker_loop(self, worker_id: int) -> None:
        """Process jobs from queue."""
        while not self._shutdown_event.is_set():
            try:
                job = await asyncio.wait_for(self._queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            dedup_key = f"{job.company_id}:{job.job_type}"

            try:
                service_logger.info(f"[worker-{worker_id}] Processing job {job.id}")

                async with asyncio.timeout(config.JOB_TIMEOUT):
                    result = await self._process_job(job)

                await self._send_result(job, result, success=True)

            except Exception as e:
                service_logger.error(f"[worker-{worker_id}] Job {job.id} failed: {e}")
                await self._send_result(job, {"error": str(e)}, success=False)

            finally:
                self._active.pop(dedup_key, None)
                self._queue.task_done()

    async def _process_job(self, job: QueuedJob) -> dict:
        """Process a single job based on job_type."""
        payload = job.payload

        if job.job_type == "career":
            return await self._process_career_job(payload)
        elif job.job_type == "culture":
            return await self._process_culture_job(payload)
        elif job.job_type == "job_detail":
            return await self._process_job_detail(job, payload)
        else:
            raise ValueError(f"Unknown job type: {job.job_type}")

    async def _process_career_job(self, payload: dict) -> dict:
        """Process career discovery job."""
        result = await discover_jobs(
            url=payload["url"],
            company_name=payload["company_name"],
            detected_ats=payload.get("detected_ats"),
            alternative_sources=payload.get("alternative_sources"),
        )

        return {
            "jobs": [j.model_dump() for j in result.jobs],
            "career_page_url": result.career_page_url,
            "ats_type": result.source,
            "llm_usage": result.llm_usage.model_dump() if result.llm_usage else None,
            "pages_scraped": result.pages_scraped,
            "pagination_limited": result.pagination_limited,
        }

    async def _process_culture_job(self, payload: dict) -> dict:
        from src.culture.analyzer import analyze_company_culture

        result = await analyze_company_culture(
            company_name=payload["company_name"],
            website=payload["website"],
            career_page_url=payload.get("career_page_url"),
        )

        return {"scraped_content": result}

    async def _process_job_detail(self, job: QueuedJob, payload: dict) -> dict:
        """Process job detail fetch."""
        result = await fetch_job_content(
            application_url=payload["application_url"],
            scraper_source=payload.get("scraper_source"),
        )

        return {
            "queue_job_id": job.id,
            "job_id": payload["job_id"],
            "raw_content": result.get("content"),
            "content_type": result.get("content_type", "text"),
            "scraper_source": result.get("source"),
        }

    async def _send_result(self, job: QueuedJob, result: dict, success: bool) -> None:
        """Send webhook with job result."""
        payload = {
            "webhook_api_version": "2.0",
            "job_id": job.id,
            "company_id": job.company_id,
            "status": "completed" if success else "failed",
            **result,
        }

        await send_webhook(job.webhook_url, payload)


worker_pool = WorkerPool()
