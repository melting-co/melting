"""
Mock Scraper microservice endpoints for testing.

Matches the real scraper service API at services/scraper/.

Magic triggers for error scenarios (put in domain or URL fields):
- "__rate_limit__" → returns 429
- "__timeout__" → delays 60s
- "__error__" → returns 500
- "__auth_fail__" → returns 401
- "__duplicate__" → returns is_duplicate=True
"""
import asyncio
import uuid
from fastapi import APIRouter, HTTPException, Request, Header
from typing import Optional

router = APIRouter()

# Track queued jobs for testing
_queued_jobs: list[dict] = []


def check_auth(authorization: Optional[str]):
    """Verify auth token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization")
    token = authorization.replace("Bearer ", "")
    if token != "fake-test-token":
        raise HTTPException(status_code=401, detail="Invalid token")


def check_magic_triggers(value: str):
    """Check for magic trigger strings."""
    if "__rate_limit__" in value:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    if "__error__" in value:
        raise HTTPException(status_code=500, detail="Internal server error")
    if "__auth_fail__" in value:
        raise HTTPException(status_code=401, detail="Authentication failed")


async def check_timeout_trigger(value: str):
    """Check for timeout trigger."""
    if "__timeout__" in value:
        await asyncio.sleep(60)


@router.get("/health")
async def health_check():
    """Scraper health check."""
    return {"status": "healthy", "service": "scraper"}


@router.post("/queue/career")
async def queue_career_scrape(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Queue a career page scrape. Matches real scraper API."""
    check_auth(authorization)
    body = await request.json()

    # Required fields from ScraperClient.queue_career_scrape
    company_id = body["company_id"]
    domain = body["domain"]
    company_name = body["company_name"]
    webhook_url = body["webhook_url"]

    # Check magic triggers in domain
    check_magic_triggers(domain)
    await check_timeout_trigger(domain)

    # Check for duplicate
    is_duplicate = "__duplicate__" in domain

    job_id = str(uuid.uuid4())
    job = {
        "job_id": job_id,
        "company_id": company_id,
        "domain": domain,
        "company_name": company_name,
        "type": "career",
        "status": "queued",
        "webhook_url": webhook_url,
    }
    _queued_jobs.append(job)

    return {
        "job_id": job_id,
        "status": "queued",
        "is_duplicate": is_duplicate,
    }


@router.post("/queue/job-detail")
async def queue_job_detail_scrape(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Queue a job detail scrape. Matches real scraper API."""
    check_auth(authorization)
    body = await request.json()

    # Required fields from ScraperClient.queue_job_detail_scrape
    job_id = body["job_id"]
    application_url = body["application_url"]
    webhook_url = body["webhook_url"]

    # Check magic triggers in URL
    check_magic_triggers(application_url)
    await check_timeout_trigger(application_url)

    # Check for duplicate
    is_duplicate = "__duplicate__" in application_url

    queue_job_id = str(uuid.uuid4())
    job = {
        "queue_job_id": queue_job_id,
        "job_id": job_id,
        "application_url": application_url,
        "type": "job-detail",
        "status": "queued",
        "webhook_url": webhook_url,
    }
    _queued_jobs.append(job)

    return {
        "queue_job_id": queue_job_id,
        "job_id": job_id,
        "status": "queued",
        "is_duplicate": is_duplicate,
    }


@router.post("/queue/site-crawl")
async def queue_site_crawl(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Queue a site crawl for news discovery. Matches real scraper API."""
    check_auth(authorization)
    body = await request.json()

    # Required fields from ScraperClient.queue_site_crawl
    company_id = body["company_id"]
    domain = body["domain"]
    webhook_url = body["webhook_url"]

    # Check magic triggers in domain
    check_magic_triggers(domain)
    await check_timeout_trigger(domain)

    # Check for duplicate
    is_duplicate = "__duplicate__" in domain

    job_id = str(uuid.uuid4())
    job = {
        "job_id": job_id,
        "company_id": company_id,
        "domain": domain,
        "type": "site-crawl",
        "status": "queued",
        "webhook_url": webhook_url,
    }
    _queued_jobs.append(job)

    return {
        "job_id": job_id,
        "status": "queued",
        "is_duplicate": is_duplicate,
    }


@router.get("/queue/undelivered")
async def get_undelivered(
    authorization: Optional[str] = Header(None),
    since_hours: int = 24,
    company_id: Optional[str] = None,
):
    """Get jobs with failed webhook delivery. Matches real scraper API."""
    check_auth(authorization)

    # Return success response with empty jobs list
    return {
        "status": "success",
        "data": {
            "jobs": []
        }
    }


@router.post("/scrape/gallery")
async def scrape_gallery(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Scrape startups.gallery. Matches real scraper API."""
    check_auth(authorization)
    body = await request.json()

    cutoff_time = body["cutoff_time"]

    return {
        "status": "success",
        "data": {
            "items": [
                {
                    "name": "Test Startup",
                    "domain": "teststartup.com",
                    "description": "A test startup for testing",
                    "founded_date": "2024-01-01",
                }
            ]
        }
    }


@router.post("/reset")
async def reset_state():
    """Reset server state between tests."""
    global _queued_jobs
    _queued_jobs = []
    return {"status": "reset"}
