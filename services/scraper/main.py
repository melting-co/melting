"""
Scraper Microservice

Stateless browser automation service for web scraping.
Runs on GCE VM with Playwright/Chromium.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from playwright.async_api import async_playwright

from core.config import config
from core.logging import logger
from core.exceptions import ScraperException
from core.browser_manager import (
    acquire_browser_slot,
    get_browser_status,
    MAX_CONCURRENT_BROWSERS,
)
from core.job_queue import job_queue
from core.background_worker import background_worker
from models import (
    CareerScrapeRequest,
    CareerBatchRequest,
    GalleryScrapeRequest,
    WebsiteScrapeRequest,
    QueueCareerRequest,
    QueueCareerResponse,
)


# =============================================================================
# App Lifecycle
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """App startup and shutdown with job queue and background worker."""
    from contextlib import suppress

    logger.info("Scraper service starting...")
    logger.info(f"Environment: {config.ENVIRONMENT}")
    logger.info(f"Max concurrent browsers: {MAX_CONCURRENT_BROWSERS}")

    # Initialize job queue
    await job_queue.initialize()

    # Recover any stale jobs from previous crash
    recovered = await job_queue.recover_stale_jobs()
    if recovered > 0:
        logger.info(f"Recovered {recovered} stale jobs on startup")

    # Start background worker
    await background_worker.start()

    # Schedule daily cleanup task
    cleanup_task = None

    async def cleanup_loop():
        while True:
            # Run cleanup immediately on startup, then every 24 hours
            deleted = await job_queue.cleanup_old_jobs(days=7)
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old jobs from queue")
            await asyncio.sleep(86400)  # 24 hours

    cleanup_task = asyncio.create_task(cleanup_loop())

    yield

    # Shutdown
    if cleanup_task:
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task

    await background_worker.stop()
    logger.info("Scraper service shutting down...")


app = FastAPI(
    title="Melting Scraper Service",
    description="Stateless browser automation for web scraping",
    version="1.0.0",
    lifespan=lifespan,
)


# =============================================================================
# Middleware: Auth + Logging
# =============================================================================

# Paths that don't require authentication
PUBLIC_PATHS = {"/health", "/health/status", "/health/browser", "/docs", "/openapi.json"}


@app.middleware("http")
async def auth_and_logging_middleware(request: Request, call_next):
    """
    Combined middleware for:
    1. Request logging
    2. Token authentication (except public paths)
    """
    start_time = datetime.now()
    path = request.url.path

    # Auth check (skip for public paths)
    if path not in PUBLIC_PATHS:
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"status": "failed", "message": "Missing or invalid Authorization header"}
            )

        token = auth_header.replace("Bearer ", "")
        if token != config.SCRAPER_AUTH_TOKEN:
            return JSONResponse(
                status_code=401,
                content={"status": "failed", "message": "Invalid authentication token"}
            )

    # Process request
    response = await call_next(request)

    # Log request
    duration_ms = (datetime.now() - start_time).total_seconds() * 1000
    logger.info(f"{request.method} {path} - {response.status_code} - {duration_ms:.0f}ms")

    return response


# =============================================================================
# Exception Handler
# =============================================================================

@app.exception_handler(ScraperException)
async def scraper_exception_handler(request: Request, exc: ScraperException):
    """Handle scraper errors with consistent response format."""
    logger.error(f"Scraper error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "failed",
            "message": exc.message,
            "error": str(exc.original_error) if exc.original_error else None
        }
    )


# =============================================================================
# Health Endpoints (Public - No Auth)
# =============================================================================

@app.get("/health")
async def health():
    """Basic health check."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/health/status")
async def health_status():
    """
    Get browser concurrency status.

    Returns current active browsers, queued requests, and max capacity.
    """
    return {
        "status": "ok",
        "browser_concurrency": get_browser_status()
    }


@app.get("/health/browser")
async def health_browser():
    """
    Deep health check - verify browser can launch.

    This is slower (~2-3 seconds) but proves Playwright works.
    Respects browser concurrency limits.
    """
    async with acquire_browser_slot():
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                        "--single-process",
                    ]
                )
                version = browser.version
                await browser.close()

            return {
                "status": "ok",
                "browser": "healthy",
                "chromium_version": version
            }
        except Exception as e:
            logger.error(f"Browser health check failed: {e}")
            raise HTTPException(status_code=503, detail=f"Browser unhealthy: {str(e)}")


# =============================================================================
# Test Endpoint (Proves Playwright Works)
# =============================================================================

@app.post("/test-browser")
async def test_browser():
    """
    Test that Playwright can launch and navigate.

    This is the first endpoint to test after deployment.
    If this works, Playwright is running correctly on GCE.
    Respects browser concurrency limits.
    """
    logger.info("Testing browser launch and navigation...")

    async with acquire_browser_slot():
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                        "--single-process",
                    ]
                )

                context = await browser.new_context()
                page = await context.new_page()

                await page.goto("https://example.com", wait_until="domcontentloaded")
                title = await page.title()

                await browser.close()

            logger.info(f"Browser test successful: {title}")
            return {
                "status": "success",
                "title": title,
                "message": "Playwright is working correctly!"
            }

        except Exception as e:
            logger.error(f"Browser test failed: {e}")
            raise HTTPException(status_code=500, detail=f"Browser test failed: {str(e)}")


# =============================================================================
# Scraping Endpoints
# =============================================================================

@app.post("/scrape/career")
async def scrape_career(request: CareerScrapeRequest):
    """
    Scrape a single company's career page.

    Request:
        {
            "domain": "stripe.com",
            "company_name": "Stripe",
            "career_page_url": "https://stripe.com/jobs"  // optional
        }

    Response:
        {
            "status": "success",
            "data": {
                "career_page_url": "https://stripe.com/jobs",
                "jobs": [...],
                "raw_content_length": 45230
            }
        }
    """
    from scrapers.career_page.scraper import career_page_scraper

    logger.info(f"Scraping career page for {request.company_name} ({request.domain})")

    async with acquire_browser_slot():
        try:
            result = await career_page_scraper.scrape_company(
                domain=request.domain,
                company_name=request.company_name,
                career_page_url=request.career_page_url
            )

            logger.info(f"Successfully scraped {len(result.jobs)} jobs from {request.company_name}")

            return {
                "status": "success",
                "data": result.model_dump()
            }

        except ValueError as e:
            # No careers page found
            logger.warning(f"Career scrape failed for {request.company_name}: {e}")
            return JSONResponse(
                status_code=404,
                content={
                    "status": "failed",
                    "message": str(e)
                }
            )
        except Exception as e:
            logger.error(f"Career scrape error for {request.company_name}: {e}", exc_info=True)
            raise ScraperException(f"Failed to scrape career page for {request.company_name}", e)


@app.post("/scrape/career/batch")
async def scrape_career_batch(request: CareerBatchRequest):
    """
    Scrape multiple companies' career pages.

    Request:
        {
            "companies": [
                {"id": "abc123", "domain": "stripe.com", "name": "Stripe", "career_page_url": null},
                {"id": "def456", "domain": "notion.so", "name": "Notion", "career_page_url": "https://notion.so/careers"}
            ]
        }

    Response:
        {
            "status": "success",
            "data": {
                "results": [
                    {"company_id": "abc123", "status": "success", ...},
                    {"company_id": "def456", "status": "failed", "error": "..."}
                ],
                "summary": {"total": 2, "success": 1, "failed": 1}
            }
        }
    """
    from scrapers.career_page.scraper import career_page_scraper

    logger.info(f"Batch scraping {len(request.companies)} companies")

    async with acquire_browser_slot():
        from scrapers.career_page.models import CareerScrapeResult

        results = []
        success_count = 0
        failed_count = 0

        async for company, result_or_error in career_page_scraper.scrape_batch(request.companies):
            company_id = company['id']

            # scrape_batch yields Tuple[company, Union[CareerScrapeResult, Exception]]
            if type(result_or_error) is CareerScrapeResult:
                results.append({
                    "company_id": company_id,
                    "status": "success",
                    "career_page_url": result_or_error.career_page_url,
                    "jobs": [job.model_dump() for job in result_or_error.jobs],
                    "raw_content_length": result_or_error.raw_content_length
                })
                success_count += 1
                logger.info(f"Batch scraped {len(result_or_error.jobs)} jobs from {company['name']}")
            else:
                # result_or_error is an Exception
                results.append({
                    "company_id": company_id,
                    "status": "failed",
                    "error": str(result_or_error)
                })
                failed_count += 1
                logger.warning(f"Batch scrape failed for {company['name']}: {result_or_error}")

        logger.info(f"Batch scrape complete: {success_count} success, {failed_count} failed")

        return {
            "status": "success",
            "data": {
                "results": results,
                "summary": {
                    "total": len(request.companies),
                    "success": success_count,
                    "failed": failed_count
                }
            }
        }


@app.post("/scrape/gallery")
async def scrape_gallery(request: GalleryScrapeRequest):
    """
    Scrape startups.gallery for new companies.

    Request:
        {
            "cutoff_time": "2025-12-20T00:00:00Z"
        }

    Response:
        {
            "status": "success",
            "data": {
                "items": [...],
                "count": 15
            }
        }
    """
    from scrapers.startups_gallery.scraper import startups_gallery_scraper

    logger.info(f"Scraping startups.gallery with cutoff: {request.cutoff_time}")

    async with acquire_browser_slot():
        try:
            items = await startups_gallery_scraper.scrape(request.cutoff_time)

            logger.info(f"Successfully scraped {len(items)} items from startups.gallery")

            return {
                "status": "success",
                "data": {
                    "items": items,
                    "count": len(items)
                }
            }

        except Exception as e:
            logger.error(f"Gallery scrape error: {e}", exc_info=True)
            raise ScraperException("Failed to scrape startups.gallery", e)


@app.post("/scrape/website")
async def scrape_website(request: WebsiteScrapeRequest):
    """
    Generic website scraping for SEO analysis.

    Request:
        {
            "url": "https://example.com",
            "extract_links": true,
            "extract_text": true
        }

    Response:
        {
            "status": "success",
            "data": {
                "url": "https://example.com",
                "title": "Example Domain",
                "text": "...",
                "links": [...],
                "html_length": 12345
            }
        }
    """
    from scrapers.infrastructure.playwright_browser import PlaywrightBrowser
    from scrapers.infrastructure.page_extractor import extract_page_content

    logger.info(f"Scraping website: {request.url}")

    async with acquire_browser_slot():
        try:
            async with PlaywrightBrowser(headless=True) as browser:
                page = await browser.new_page()
                await browser.navigate_with_rate_limit(page, request.url)

                content = await extract_page_content(
                    page,
                    include_html=False,
                    include_links=request.extract_links
                )

                response_data = {
                    "url": content['url'],
                    "title": content['title'],
                    "text": content['text'] if request.extract_text else None,
                    "html_length": content['metadata']['content_length']
                }

                if request.extract_links:
                    response_data["links"] = content['links']

                return {
                    "status": "success",
                    "data": response_data
                }

        except Exception as e:
            logger.error(f"Website scrape error: {e}", exc_info=True)
            raise ScraperException(f"Failed to scrape {request.url}", e)


# =============================================================================
# Job Queue Endpoints
# =============================================================================

@app.post("/queue/career", response_model=QueueCareerResponse)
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


@app.get("/queue/jobs/{job_id}")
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


@app.get("/queue/stats")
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
