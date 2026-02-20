"""
Job content fetcher — fetch full content of a single job listing.

Routes to ATS HTTP clients for known platforms, Playwright for custom pages.
Career discovery has moved to jobs/discover.py.
"""

from typing import Dict, Optional

from ats import registry
from browser import browser_pool
from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger

MAX_CONTENT_SIZE = 100_000


async def fetch_job_content(application_url: str, scraper_source: Optional[str] = None) -> Dict:
    """
    Fetch full content of a single job listing.

    Routes to HTTP clients for known ATS platforms (fast, no browser needed).
    Falls back to Playwright for custom career pages.

    Args:
        application_url: Job application URL to fetch content from
        scraper_source: Source hint — if it's a known ATS type, uses HTTP client

    Returns:
        {"content": str, "content_type": str, "source": str, ...}

    Raises:
        ScraperException: If fetching fails
    """
    ats_type = None

    if scraper_source:
        module = registry.get_by_type(scraper_source)
        if module:
            ats_type = scraper_source

    if not ats_type:
        match = registry.detect(application_url)
        if match:
            ats_type = match.ats_type

    if ats_type:
        logger.info(f"Fetching job content via {ats_type} HTTP client: {application_url}")
        module = registry.get_by_type(ats_type)
        result = await module.client.fetch_job_content(application_url)
        result["source"] = ats_type
        return result
    else:
        logger.info(f"Fetching job content via Playwright: {application_url}")
        return await _fetch_content_with_playwright(application_url)


async def _fetch_content_with_playwright(application_url: str) -> Dict:
    """Fetch single job content using Playwright browser."""
    from browser.extractor import extract_page_content

    async with browser_pool.acquire() as browser:
        page = await browser.new_page()
        try:
            await page.goto(application_url, wait_until="domcontentloaded", timeout=30000)

            await page.wait_for_timeout(5000)

            try:
                await page.wait_for_selector("h1, h2, [role='main'], article", timeout=10000)
            except Exception:
                logger.warning(f"No main content selector found, continuing anyway")

            extracted = await extract_page_content(page, max_text_length=MAX_CONTENT_SIZE)
            content = extracted["text"]

            if not content.strip():
                logger.warning("inner_text returned empty, trying text_content fallback")
                content = await page.text_content("body") or ""

            if len(content) > MAX_CONTENT_SIZE:
                logger.warning(
                    f"Content exceeded size limit "
                    f"({len(content)} > {MAX_CONTENT_SIZE}), truncating"
                )
                content = content[:MAX_CONTENT_SIZE]

            return {
                "content": content,
                "content_type": "text",
                "source": "company_site",
            }

        except Exception as e:
            raise ScraperException(f"Playwright failed to fetch {application_url}", e)

        finally:
            await page.close()
