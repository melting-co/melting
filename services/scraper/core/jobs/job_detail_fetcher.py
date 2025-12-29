"""
Job Detail Fetcher - Fetches Individual Job Page Content

Routes job detail fetching to the appropriate method:
- Known ATS platforms (Ashby, Greenhouse, Lever, YC, Dover) → HTTP clients (fast)
- Custom career pages → Playwright browser (slower, but handles any page)

Returns content for extraction in the main app.
"""

from typing import Dict, Optional

from connectors.ashby_client import ashby_client
from connectors.dover_client import dover_client
from connectors.greenhouse_client import greenhouse_client
from connectors.lever_client import lever_client
from connectors.yc_client import yc_client
from core.exceptions import ScraperException
from core.logging import logger

# Simple dict of ATS clients - no registry needed
ATS_CLIENTS = {
    "ashby": ashby_client,
    "lever": lever_client,
    "greenhouse": greenhouse_client,
    "yc": yc_client,
    "dover": dover_client,
}

# URL patterns to detect ATS type
ATS_URL_PATTERNS = {
    "ashbyhq.com": "ashby",
    "greenhouse.io": "greenhouse",
    "lever.co": "lever",
    "ycombinator.com": "yc",
    "app.dover.com": "dover",
}

# Content size limit (100KB)
MAX_CONTENT_SIZE = 100_000


def _detect_ats_from_url(url: str) -> Optional[str]:
    """Detect ATS type from URL patterns."""
    url_lower = url.lower()
    for pattern, ats_name in ATS_URL_PATTERNS.items():
        if pattern in url_lower:
            return ats_name
    return None


async def _fetch_via_playwright(application_url: str) -> Dict:
    """
    Fetch job content using Playwright browser with stealth.

    Used for custom career pages that don't use a known ATS.

    Returns:
        Dict with content, content_type, and source
    """
    from scrapers.infrastructure import browser_pool
    from scrapers.infrastructure.page_extractor import extract_page_content

    async with browser_pool.acquire() as browser:
        page = await browser.new_page()
        try:
            await page.goto(application_url, wait_until="domcontentloaded", timeout=30000)

            # Wait for dynamic content and Cloudflare challenges to clear
            await page.wait_for_timeout(5000)

            # Wait for page content to render (React/SPA apps need this)
            try:
                await page.wait_for_selector("h1, h2, [role='main'], article", timeout=10000)
            except Exception:
                logger.warning(f"No main content selector found, continuing anyway")

            # Extract the page content
            extracted = await extract_page_content(page, max_text_length=MAX_CONTENT_SIZE)
            content = extracted["text"]

            # Fallback: if inner_text returns empty but page has content, use text_content
            if not content.strip():
                logger.warning("inner_text returned empty, trying text_content fallback")
                content = await page.text_content("body") or ""

            # Enforce content size limit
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


async def fetch_job_content(application_url: str, scraper_source: Optional[str]) -> Dict:
    """
    Fetch job content using the best available method.

    Routes to HTTP clients for known ATS platforms (fast, no browser needed).
    Falls back to Playwright for custom career pages.

    Args:
        application_url: Job application URL to fetch content from
        scraper_source: Source identifier - if it's a known ATS type, uses HTTP client

    Returns:
        {
            "content": "...",       # Job description content
            "content_type": "html" | "text",
            "source": "ashby" | "greenhouse" | "lever" | "yc" | "dover" | "company_site",
            "title": "...",         # Optional - from HTTP clients
            "location": "...",      # Optional - from HTTP clients
        }

    Raises:
        ScraperException: If fetching fails
    """
    # Determine ATS type from source hint or URL detection
    ats_type = None

    if scraper_source and scraper_source in ATS_CLIENTS:
        ats_type = scraper_source
    else:
        ats_type = _detect_ats_from_url(application_url)

    # Route to appropriate fetcher
    if ats_type:
        logger.info(f"Fetching job content via {ats_type} HTTP client: {application_url}")
        client = ATS_CLIENTS[ats_type]
        result = await client.fetch_job_content(application_url)
        result["source"] = ats_type
        return result
    else:
        logger.info(f"Fetching job content via Playwright: {application_url}")
        return await _fetch_via_playwright(application_url)
