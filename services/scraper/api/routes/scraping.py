"""
Scraping Routes

Endpoints for browser-based web scraping operations.
Career scraping is handled via the job queue (/queue/career).
"""

from fastapi import APIRouter, HTTPException
from playwright.async_api import async_playwright
from pydantic import BaseModel

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.job_fetching import fetch_job_content
from scrapers.playwright import browser_pool
from api.models import GalleryScrapeRequest


class FetchJobRequest(BaseModel):
    """Request to fetch job content with smart ATS routing."""

    url: str
    scraper_source: str | None = None  # Optional hint: 'ashby', 'greenhouse', 'lever', 'dover', 'yc'


router = APIRouter(prefix="/scrape", tags=["Scraping"])


@router.post("/gallery")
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

    async with browser_pool.acquire() as browser:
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


@router.post("/job")
async def scrape_job(request: FetchJobRequest):
    """
    Fetch job posting content with smart ATS routing.

    Automatically detects the job board type from the URL and routes to
    the appropriate fetcher:
    - Ashby, Greenhouse, Lever, Dover, YC -> HTTP API (fast, no browser)
    - Custom career pages -> Playwright browser (handles JS rendering)

    Request:
        {
            "url": "https://jobs.ashbyhq.com/company/job-id",
            "scraper_source": "ashby"  // optional hint
        }

    Response:
        {
            "status": "success",
            "data": {
                "content": "Job description text...",
                "content_type": "html" | "text",
                "source": "ashby" | "greenhouse" | "lever" | "dover" | "yc" | "company_site",
                "title": "Software Engineer",  // if available
                "location": "San Francisco, CA"  // if available
            }
        }
    """
    logger.info(f"Fetching job content: {request.url}")

    try:
        result = await fetch_job_content(
            application_url=request.url,
            scraper_source=request.scraper_source,
        )

        logger.info(
            f"Successfully fetched job via {result['source']}: "
            f"{result.get('title', 'Unknown')} ({len(result['content'])} chars)"
        )

        return {
            "status": "success",
            "data": result,
        }

    except ScraperException as e:
        logger.error(f"Job fetch error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Job fetch error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch job: {str(e)}")


# Test endpoint to verify browser works
test_router = APIRouter(tags=["Testing"])


@test_router.post("/test-browser")
async def test_browser():
    """
    Test that Playwright can launch and navigate.

    This is the first endpoint to test after deployment.
    If this works, Playwright is running correctly on GCE.
    Respects browser concurrency limits.
    """
    logger.info("Testing browser launch and navigation...")

    async with browser_pool.acquire():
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
