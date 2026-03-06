"""Browser-based job discovery with pagination and LLM extraction."""

from src.browser import browser_pool, paginate_and_collect_pages
from src.config import config
from src.discovery.models import DiscoveryResult
from src.exceptions import BrowserException
from src.llm import extract_jobs_from_pages, get_client, get_semaphore
from src.logging_config import service_logger


async def discover_via_browser(
    url: str,
    company_name: str,
) -> DiscoveryResult:
    """
    Browser-based discovery:
    1. Navigate to URL
    2. Paginate (infinite scroll, load more, next button) — max 20 pages
    3. Extract page content
    4. Send to LLM for job extraction
    """
    try:
        async with browser_pool.acquire() as browser:
            page = await browser.new_page()
            try:
                # Navigate
                await browser.navigate_with_rate_limit(page, url)

                # Paginate and collect content
                pages, pagination_limited = await paginate_and_collect_pages(
                    page,
                    max_pages=config.MAX_PAGINATION_PAGES,
                )

                if pagination_limited:
                    service_logger.warning(
                        f"[discover] {company_name}: Pagination limit reached "
                        f"({config.MAX_PAGINATION_PAGES} pages), some jobs may be missing"
                    )

                service_logger.info(f"[discover] {company_name}: Collected {len(pages)} pages")

            finally:
                await page.close()

        # LLM extraction (outside browser context to release browser sooner)
        client = get_client()
        semaphore = get_semaphore()

        extraction_result = await extract_jobs_from_pages(
            client=client,
            semaphore=semaphore,
            pages=pages,
            base_url=url,
            company_name=company_name,
            model=config.LLM_MODEL,
        )

        service_logger.info(
            f"[discover] {company_name}: {len(extraction_result.jobs)} jobs extracted"
        )

        return DiscoveryResult(
            career_page_url=url,
            jobs=extraction_result.jobs,
            source="company_site",
            llm_usage=extraction_result.llm_usage,
            pages_scraped=len(pages),
            pagination_limited=pagination_limited,
        )

    except Exception as e:
        service_logger.error(f"[discover] {company_name}: Browser discovery failed: {e}")
        raise BrowserException(f"Browser discovery failed: {e}")
