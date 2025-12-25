"""
Job Queue Routes

Endpoints for managing async scraping jobs.
"""

from fastapi import APIRouter, HTTPException

from core.browser_manager import get_browser_status
from core.job_queue import job_queue
from core.logging import logger
from models import QueueCareerRequest, QueueCareerResponse

router = APIRouter(prefix="/queue", tags=["Queue"])


@router.post("/career", response_model=QueueCareerResponse)
async def queue_career_scrape(request: QueueCareerRequest):
    """
    Queue a career page scrape for async processing.

    Returns immediately with job_id. Results delivered via webhook.

    Request:
        {
            "company_id": "abc123",
            "domain": "stripe.com",
            "company_name": "Stripe",
            "career_page_url": "https://stripe.com/jobs",
            "webhook_url": "https://api.melting.io/api/webhooks/scraper/job-complete"
        }

    Response:
        {
            "job_id": "uuid",
            "status": "queued",
            "is_duplicate": false
        }
    """
    logger.info(f"Queueing career scrape for {request.company_name} ({request.company_id})")

    result = await job_queue.enqueue(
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
        job_id=result["id"],
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@router.get("/jobs/{job_id}")
async def get_queue_job(job_id: str):
    """Get status and details of a queued job."""
    job = await job_queue.get_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "status": "success",
        "data": {
            "id": job["id"],
            "job_type": job["job_type"],
            "company_id": job["company_id"],
            "status": job["status"],
            "created_at": job["created_at"],
            "started_at": job["started_at"],
            "completed_at": job["completed_at"],
            "error": job["error"],
            "retry_count": job["retry_count"],
        }
    }


@router.get("/stats")
async def get_queue_stats():
    """Get job queue statistics for monitoring."""
    stats = await job_queue.get_queue_stats()

    return {
        "status": "success",
        "data": {
            "queue_stats": stats,
            "browser_concurrency": get_browser_status(),
        }
    }
