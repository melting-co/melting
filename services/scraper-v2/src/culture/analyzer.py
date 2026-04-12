"""Culture scraping pipeline: scrape company pages and return raw content."""

from typing import Dict, List, Optional, Tuple

from src.browser.pool import browser_pool
from src.culture.models import CultureScrapeResult, ScrapedPage
from src.logging_config import service_logger

# Pages to attempt scraping (in priority order)
ABOUT_PATHS = ["/about", "/about-us", "/company"]
CULTURE_PATHS = ["/culture", "/life", "/values"]


async def analyze_company_culture(
    company_name: str,
    website: str,
    career_page_url: Optional[str] = None,
) -> Dict:
    """Scrape company pages and return raw content for culture analysis."""
    pages_content, sources_used, source_urls = await _scrape_company_pages(
        website, career_page_url
    )

    if not pages_content:
        raise ValueError("No public pages found")

    pages = []
    for content, source, url in zip(pages_content, sources_used, source_urls):
        # Strip the "=== LABEL ===" prefix added during scraping
        clean_content = content.split("\n", 1)[1] if "\n" in content else content
        pages.append(ScrapedPage(source=source, url=url, content=clean_content))

    result = CultureScrapeResult(pages=pages, pages_scraped=len(pages))
    return result.model_dump()


async def _scrape_company_pages(
    website: str,
    career_page_url: Optional[str] = None,
) -> Tuple[List[str], List[str], List[str]]:
    """Scrape up to 3 company pages. Returns (contents, source_names, source_urls)."""
    contents = []
    sources = []
    urls = []

    # Normalize website URL
    base_url = website.rstrip("/")
    if not base_url.startswith("http"):
        base_url = f"https://{base_url}"

    # 1. Careers page
    if career_page_url:
        content = await _fetch_page(career_page_url)
        if content:
            contents.append(f"=== CAREERS PAGE ===\n{content}")
            sources.append("careers_page")
            urls.append(career_page_url)

    # 2. About page (try multiple paths)
    for path in ABOUT_PATHS:
        url = f"{base_url}{path}"
        content = await _fetch_page(url)
        if content:
            contents.append(f"=== ABOUT PAGE ===\n{content}")
            sources.append("about_page")
            urls.append(url)
            break

    # 3. Culture page (try multiple paths)
    for path in CULTURE_PATHS:
        url = f"{base_url}{path}"
        content = await _fetch_page(url)
        if content:
            contents.append(f"=== CULTURE PAGE ===\n{content}")
            sources.append("culture_page")
            urls.append(url)
            break

    return contents, sources, urls


async def _fetch_page(url: str) -> Optional[str]:
    """Fetch a single page using the browser pool. Returns text content or None."""
    try:
        async with browser_pool.acquire() as browser:
            page = await browser.new_page()
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=15000)
                if not response or response.status >= 400:
                    return None

                # Extract text content
                content = await page.evaluate("() => document.body.innerText")
                if not content or len(content.strip()) < 100:
                    return None

                # Truncate to avoid excessive content size
                return content[:15000]
            finally:
                await page.close()
    except Exception as e:
        service_logger.warning(f"Failed to fetch {url}: {e}")
        return None
