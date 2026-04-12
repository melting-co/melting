"""API routes."""

from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException

from src.browser.pool import browser_pool
from src.config import config
from src.queue.models import QueuedJob
from src.queue.worker import worker_pool

from src.jobs import fetch_job_content

from .models import (
    CareerScrapeRequest,
    CultureQueueRequest,
    FetchJobRequest,
    HealthResponse,
    JobDetailQueueResponse,
    JobDetailRequest,
    QueueResponse,
    StatusResponse,
)

router = APIRouter()


async def verify_auth(authorization: str = Header(...)) -> str:
    """Verify bearer token authentication."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    token = authorization[7:]
    if token != config.SCRAPER_AUTH_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid token")

    return token


@router.post("/queue/career")
async def queue_career_scrape(
    request: CareerScrapeRequest,
    _: str = Depends(verify_auth),
) -> QueueResponse:
    """Queue a career page scrape job."""
    result = await worker_pool.enqueue(
        QueuedJob(
            id=str(uuid4()),
            job_type="career",
            company_id=request.company_id,
            payload={
                "url": request.career_page_url,
                "company_name": request.company_name,
                "detected_ats": request.detected_ats,
                "alternative_sources": request.alternative_sources,
            },
            webhook_url=request.webhook_url,
        )
    )
    return QueueResponse(
        job_id=result.job_id,
        status="queued",
        is_duplicate=result.is_duplicate,
    )


@router.post("/queue/culture")
async def queue_culture_analysis(
    request: CultureQueueRequest,
    _: str = Depends(verify_auth),
) -> QueueResponse:
    """Queue a culture analysis job."""
    result = await worker_pool.enqueue(
        QueuedJob(
            id=str(uuid4()),
            job_type="culture",
            company_id=request.company_id,
            payload={
                "website": request.website,
                "company_name": request.company_name,
                "career_page_url": request.career_page_url,
            },
            webhook_url=request.webhook_url,
        )
    )
    return QueueResponse(
        job_id=result.job_id,
        status="queued",
        is_duplicate=result.is_duplicate,
    )


@router.post("/queue/job-detail")
async def queue_job_detail_scrape(
    request: JobDetailRequest,
    _: str = Depends(verify_auth),
) -> JobDetailQueueResponse:
    """Queue a job detail scrape."""
    queue_job_id = str(uuid4())
    result = await worker_pool.enqueue(
        QueuedJob(
            id=queue_job_id,
            job_type="job_detail",
            company_id=request.job_id,  # Using job_id as company_id for dedup
            payload={
                "job_id": request.job_id,
                "application_url": request.application_url,
                "scraper_source": request.scraper_source,
            },
            webhook_url=request.webhook_url,
        )
    )
    return JobDetailQueueResponse(
        queue_job_id=result.job_id,
        job_id=request.job_id,
        status="queued",
        is_duplicate=result.is_duplicate,
    )


@router.post("/scrape/job")
async def scrape_job(
    request: FetchJobRequest,
    _: str = Depends(verify_auth),
):
    """Synchronous job content fetch."""
    try:
        result = await fetch_job_content(
            application_url=request.url,
            scraper_source=request.scraper_source,
        )
        return {
            "status": "success",
            "data": result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/health/status")
async def health_status() -> StatusResponse:
    return StatusResponse(
        status="ok",
        queue=worker_pool.get_stats(),
        browser_pool=browser_pool.get_stats(),
    )
