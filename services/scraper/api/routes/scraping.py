"""
Scraping Routes

Endpoints for browser-based web scraping operations.
Career scraping is handled via the job queue (/queue/career).
"""

from fastapi import APIRouter, HTTPException
from playwright.async_api import async_playwright

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from scrapers.playwright import browser_pool
from api.models import GalleryScrapeRequest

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
