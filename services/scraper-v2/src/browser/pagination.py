"""Pagination helpers for web scraping."""

from typing import Any, Dict, List, Tuple

from patchright.async_api import Page, TimeoutError

from src.config import config
from src.exceptions import ScraperException
from src.logging_config import service_logger

from .extractor import extract_page_content


async def paginate_and_collect_pages(
    page: Page,
    max_pages: int | None = None,
) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Collect multiple pages of content using best-effort pagination.

    Tries pagination methods in order (infinite scroll, load more, next button)
    and collects page content at each step.

    Args:
        page: Playwright page (already navigated to initial page)
        max_pages: Maximum pages to collect (defaults to config.MAX_PAGINATION_PAGES)

    Returns:
        Tuple of (pages, pagination_limited):
        - pages: List of page content dicts [{"text": "...", "links": [...]}, ...]
        - pagination_limited: True if we hit max_pages limit (some jobs may be missing)
    """
    if max_pages is None:
        max_pages = config.MAX_PAGINATION_PAGES

    pages = []
    pagination_limited = False

    # Scroll down first to trigger lazy-loaded content (many sites render content
    # only when scrolled into view, even without infinite scroll)
    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    await page.wait_for_timeout(2000)
    await page.evaluate('window.scrollTo(0, 0)')  # Scroll back to top
    await page.wait_for_timeout(500)

    # Extract initial page content
    initial_content = await extract_page_content(page, include_links=True)
    pages.append(initial_content)
    service_logger.info(f"Collected page 1 ({len(initial_content['text'])} chars)")

    # Method 1: Try infinite scroll
    initial_height = await page.evaluate('document.body.scrollHeight')
    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    await page.wait_for_timeout(2000)
    new_height = await page.evaluate('document.body.scrollHeight')

    if new_height > initial_height:
        service_logger.info("Detected infinite scroll, collecting pages...")

        for i in range(max_pages - 1):
            prev_height = await page.evaluate('document.body.scrollHeight')
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(2000)
            curr_height = await page.evaluate('document.body.scrollHeight')

            if curr_height == prev_height:
                service_logger.info(f"No new content after scroll {i + 1}, stopping. Total pages: {len(pages)}")
                break

            content = await extract_page_content(page, include_links=True)

            if any(content['text'] == prev_page['text'] for prev_page in pages):
                service_logger.info(f"Duplicate content detected after scroll {i + 1}, stopping. Total pages: {len(pages)}")
                break

            pages.append(content)
            service_logger.info(f"Scrolled, collected page {len(pages)} ({len(content['text'])} chars)")

            if len(pages) >= max_pages:
                pagination_limited = True
                service_logger.warning(f"Pagination limit reached ({max_pages} pages), some jobs may be missing")
                break

        return pages, pagination_limited

    # Method 2: Try "Load More" button
    load_more_selectors = [
        'button:has-text("Load More")',
        'button:has-text("Show More")',
        'button:has-text("View More")',
        'button:has-text("See More")',
        'a:has-text("Load More")',
        '[data-testid*="load-more"]',
    ]

    for selector in load_more_selectors:
        button = page.locator(selector).first
        try:
            is_visible = await button.is_visible(timeout=1000)
        except TimeoutError:
            continue

        if is_visible:
            service_logger.info(f"Detected load more button ({selector}), collecting pages...")

            for i in range(max_pages - 1):
                # Scroll button into view before clicking
                await button.scroll_into_view_if_needed()
                await button.click()
                await page.wait_for_timeout(3000)  # Wait for content to load

                content = await extract_page_content(page, include_links=True)

                if any(content['text'] == prev_page['text'] for prev_page in pages):
                    service_logger.info(f"Duplicate content detected after click {i + 1}, stopping. Total pages: {len(pages)}")
                    break

                pages.append(content)
                service_logger.info(f"Clicked load more, collected page {len(pages)} ({len(content['text'])} chars)")

                if len(pages) >= max_pages:
                    pagination_limited = True
                    service_logger.warning(f"Pagination limit reached ({max_pages} pages), some jobs may be missing")
                    break

                # Re-query button (DOM may have changed after click)
                button = page.locator(selector).first
                try:
                    if not await button.is_visible(timeout=3000):
                        service_logger.info(f"Load more button gone. Total pages: {len(pages)}")
                        break
                except TimeoutError:
                    service_logger.info(f"Load more button gone. Total pages: {len(pages)}")
                    break

            return pages, pagination_limited

    # Method 3: Try "Next" button
    next_button_selectors = [
        'a:has-text("Next")',
        'button:has-text("Next")',
        '[aria-label*="Next"]',
        '[data-testid*="next"]',
    ]

    for selector in next_button_selectors:
        button = page.locator(selector).first
        try:
            is_visible = await button.is_visible(timeout=1000)
            is_disabled = await button.is_disabled(timeout=1000)
        except TimeoutError:
            continue

        if is_visible and not is_disabled:
            service_logger.info(f"Detected next button ({selector}), collecting pages...")

            for i in range(max_pages - 1):
                try:
                    is_visible = await button.is_visible(timeout=1000)
                    is_disabled = await button.is_disabled(timeout=1000)

                    if not is_visible or is_disabled:
                        service_logger.info(f"Next button not available after {i + 1} clicks. Total pages: {len(pages)}")
                        break
                except TimeoutError:
                    service_logger.info(f"Next button disappeared after {i + 1} clicks. Total pages: {len(pages)}")
                    break

                await button.click()
                await page.wait_for_timeout(2000)

                content = await extract_page_content(page, include_links=True)

                if any(content['text'] == prev_page['text'] for prev_page in pages):
                    service_logger.info(f"Duplicate content detected after click {i + 1}, stopping. Total pages: {len(pages)}")
                    break

                pages.append(content)
                service_logger.info(f"Clicked next, collected page {len(pages)} ({len(content['text'])} chars)")

                if len(pages) >= max_pages:
                    pagination_limited = True
                    service_logger.warning(f"Pagination limit reached ({max_pages} pages), some jobs may be missing")
                    break

            return pages, pagination_limited

    service_logger.info("No pagination detected, returning 1 page")
    return pages, pagination_limited
