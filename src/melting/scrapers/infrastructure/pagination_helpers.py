from typing import Any, Dict, List

from playwright.async_api import Page, TimeoutError

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger as logger
from melting.scrapers.infrastructure.page_extractor import extract_page_content


async def paginate_with_button(
    page: Page,
    button_selector: str,
    max_pages: int = 10,
    wait_after_click: str = 'networkidle',
    wait_timeout_ms: int = 30000
) -> int:
    """
    Click "Load More" button repeatedly until it disappears.

    Args:
        page: Playwright page
        button_selector: CSS selector for button (e.g., 'button:has-text("Load More")')
        max_pages: Maximum number of clicks
        wait_after_click: Wait strategy ('load', 'networkidle', 'domcontentloaded')
        wait_timeout_ms: Timeout for button to appear

    Returns:
        Number of pages loaded

    Example:
        pages = await paginate_with_button(page, 'button:has-text("Load More")')
    """
    pages_loaded = 1  # Initial page

    for i in range(max_pages):
        try:
            # Check if button exists and is visible
            button = page.locator(button_selector)
            is_visible = await button.is_visible(timeout=2000)

            if not is_visible:
                logger.debug(f"Button not visible after {i} clicks")
                break

            # Click button
            await button.click()
            logger.info(f"Clicked load more button (page {i + 2})")

            # Wait for content to load
            await page.wait_for_load_state(wait_after_click, timeout=wait_timeout_ms)
            pages_loaded += 1

        except TimeoutError:
            logger.debug(f"Button disappeared after {i} clicks")
            break
        except Exception as e:
            raise SystemOperationException(f"Pagination failed at page {i + 1}", e)

    logger.info(f"Loaded {pages_loaded} pages total")
    return pages_loaded


async def paginate_with_urls(
    page: Page,
    url_pattern: str,
    start_page: int = 1,
    max_pages: int = 10,
    stop_on_empty: bool = True
) -> int:
    """
    Navigate through numbered pages using URL pattern.

    Args:
        page: Playwright page
        url_pattern: URL with placeholder (e.g., "https://site.com/news?page={}")
        start_page: Starting page number
        max_pages: Maximum pages to load
        stop_on_empty: Stop if page appears empty

    Returns:
        Number of pages loaded

    Example:
        pages = await paginate_with_urls(page, "https://site.com/jobs?page={}")
    """
    pages_loaded = 0

    for page_num in range(start_page, start_page + max_pages):
        url = url_pattern.format(page_num)
        logger.info(f"Navigating to page {page_num}: {url}")

        try:
            await page.goto(url, wait_until='networkidle')
            pages_loaded += 1

            # Check if page is empty
            if stop_on_empty:
                body_text = await page.inner_text('body')
                if len(body_text.strip()) < 100:  # Arbitrary threshold
                    logger.info(f"Page {page_num} appears empty, stopping")
                    break

        except Exception as e:
            raise SystemOperationException(f"Failed to load page {page_num}", e)

    logger.info(f"Loaded {pages_loaded} pages")
    return pages_loaded


async def paginate_with_infinite_scroll(
    page: Page,
    max_scrolls: int = 10,
    scroll_delay_ms: int = 2000
) -> int:
    """
    Scroll to bottom repeatedly to trigger lazy loading.

    Args:
        page: Playwright page
        max_scrolls: Maximum number of scrolls
        scroll_delay_ms: Delay after each scroll to wait for content

    Returns:
        Number of successful scrolls

    Example:
        scrolls = await paginate_with_infinite_scroll(page, max_scrolls=20)
    """
    scrolls = 0

    for i in range(max_scrolls):
        # Get current page height
        previous_height = await page.evaluate('document.body.scrollHeight')

        # Scroll to bottom
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        logger.info(f"Scrolled to bottom (scroll {i + 1})")

        # Wait for content to load
        await page.wait_for_timeout(scroll_delay_ms)

        # Check if new content loaded
        new_height = await page.evaluate('document.body.scrollHeight')

        if new_height == previous_height:
            logger.info(f"No new content after scroll {i + 1}, stopping")
            break

        scrolls += 1

    logger.info(f"Performed {scrolls} scrolls")
    return scrolls


async def paginate_with_next_button(
    page: Page,
    next_button_selector: str,
    max_pages: int = 10
) -> int:
    """
    Click "Next" button repeatedly for traditional pagination.

    Args:
        page: Playwright page
        next_button_selector: CSS selector for next button
        max_pages: Maximum pages to load

    Returns:
        Number of pages loaded

    Example:
        pages = await paginate_with_next_button(page, 'a:has-text("Next")')
    """
    pages_loaded = 1  # Initial page

    for i in range(max_pages):
        try:
            # Check if next button exists and is enabled
            next_button = page.locator(next_button_selector)
            is_visible = await next_button.is_visible(timeout=2000)
            is_disabled = await next_button.is_disabled(timeout=1000)

            if not is_visible or is_disabled:
                logger.debug(f"Next button not available after {i} clicks")
                break

            # Click next button
            await next_button.click()
            await page.wait_for_load_state('networkidle')
            pages_loaded += 1
            logger.info(f"Loaded page {pages_loaded}")

        except Exception as e:
            raise SystemOperationException("Pagination failed", e)

    logger.info(f"Loaded {pages_loaded} pages total")
    return pages_loaded


async def apply_best_effort_pagination(page: Page, max_iterations: int = 10) -> None:
    """
    Try common pagination patterns. Stop after first successful method.

    Best-effort approach for career pages where we don't know the pagination type.
    Tries infinite scroll first, then load-more buttons.

    Args:
        page: Playwright page
        max_iterations: Maximum pagination iterations

    Returns:
        None (modifies page state in place)
    """
    # Method 1: Check for infinite scroll
    initial_height = await page.evaluate('document.body.scrollHeight')
    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    await page.wait_for_timeout(2000)
    new_height = await page.evaluate('document.body.scrollHeight')

    if new_height > initial_height:
        # Has infinite scroll - continue scrolling
        logger.info("Detected infinite scroll, continuing...")
        for _ in range(max_iterations):
            prev_height = await page.evaluate('document.body.scrollHeight')
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(2000)
            curr_height = await page.evaluate('document.body.scrollHeight')
            if curr_height == prev_height:
                break
        logger.info(f"Infinite scroll complete, final height: {curr_height}")
        return

    # Method 2: Check for "Load More" / "Show More" button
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
            # Selector not found within timeout, try next selector
            logger.debug(f"Selector not found: {selector}")
            continue

        if is_visible:
            logger.debug(f"Found load more button: {selector}")
            for iteration in range(max_iterations):
                try:
                    if not await button.is_visible(timeout=1000):
                        break
                except TimeoutError:
                    break
                await button.click()
                # Wait for content to load after click
                await page.wait_for_timeout(2000)
                logger.debug(f"Load more click {iteration + 1} complete")
            logger.debug("Load more pagination complete")
            return

    # Method 3: No pagination detected, use initial page content
    logger.debug("No pagination detected, using initial page content")
    return


async def paginate_and_collect_pages(
    page: Page,
    max_pages: int = 20
) -> List[Dict[str, Any]]:
    """
    Collect multiple pages of content using best-effort pagination.

    Tries pagination methods in order (infinite scroll, load more, next button)
    and collects page content at each step.

    Args:
        page: Playwright page (already navigated to initial page)
        max_pages: Maximum number of pages to collect

    Returns:
        List of page content dicts: [{"text": "...", "links": [...]}, ...]

    Example:
        pages = await paginate_and_collect_pages(page, max_pages=20)
        # pages[0] = initial page content
        # pages[1] = content after first scroll/click
        # etc.
    """
    pages = []

    # Extract initial page content
    initial_content = await extract_page_content(page, include_links=True)
    pages.append(initial_content)
    logger.info(f"Collected page 1 ({len(initial_content['text'])} chars)")

    # Method 1: Try infinite scroll
    initial_height = await page.evaluate('document.body.scrollHeight')
    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    await page.wait_for_timeout(2000)
    new_height = await page.evaluate('document.body.scrollHeight')

    if new_height > initial_height:
        # Has infinite scroll - continue scrolling
        logger.info("Detected infinite scroll, collecting pages...")

        for i in range(max_pages - 1):  # -1 because we already have the first page
            prev_height = await page.evaluate('document.body.scrollHeight')
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(2000)
            curr_height = await page.evaluate('document.body.scrollHeight')

            if curr_height == prev_height:
                logger.info(f"No new content after scroll {i + 1}, stopping. Total pages: {len(pages)}")
                break

            # Extract content after scroll
            content = await extract_page_content(page, include_links=True)

            # Check for duplicate content
            if any(content['text'] == prev_page['text'] for prev_page in pages):
                logger.info(f"Duplicate content detected after scroll {i + 1}, stopping. Total pages: {len(pages)}")
                break

            pages.append(content)
            logger.info(f"Scrolled, collected page {len(pages)} ({len(content['text'])} chars)")

        return pages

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
            logger.info(f"Detected load more button ({selector}), collecting pages...")

            for i in range(max_pages - 1):  # -1 because we already have the first page
                try:
                    if not await button.is_visible(timeout=1000):
                        logger.info(f"Button disappeared after {i + 1} clicks. Total pages: {len(pages)}")
                        break
                except TimeoutError:
                    logger.info(f"Button disappeared after {i + 1} clicks. Total pages: {len(pages)}")
                    break

                await button.click()
                await page.wait_for_timeout(2000)

                # Extract content after click
                content = await extract_page_content(page, include_links=True)

                # Check for duplicate content
                if any(content['text'] == prev_page['text'] for prev_page in pages):
                    logger.info(f"Duplicate content detected after click {i + 1}, stopping. Total pages: {len(pages)}")
                    break

                pages.append(content)
                logger.info(f"Clicked load more, collected page {len(pages)} ({len(content['text'])} chars)")

            return pages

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
            logger.info(f"Detected next button ({selector}), collecting pages...")

            for i in range(max_pages - 1):  # -1 because we already have the first page
                try:
                    is_visible = await button.is_visible(timeout=1000)
                    is_disabled = await button.is_disabled(timeout=1000)

                    if not is_visible or is_disabled:
                        logger.info(f"Next button not available after {i + 1} clicks. Total pages: {len(pages)}")
                        break
                except TimeoutError:
                    logger.info(f"Next button disappeared after {i + 1} clicks. Total pages: {len(pages)}")
                    break

                await button.click()
                # Use timeout instead of networkidle - SPAs often have continuous network activity
                await page.wait_for_timeout(2000)

                # Extract content after navigation
                content = await extract_page_content(page, include_links=True)

                # Check for duplicate content
                if any(content['text'] == prev_page['text'] for prev_page in pages):
                    logger.info(f"Duplicate content detected after click {i + 1}, stopping. Total pages: {len(pages)}")
                    break

                pages.append(content)
                logger.info(f"Clicked next, collected page {len(pages)} ({len(content['text'])} chars)")

            return pages

    # No pagination detected - return just the initial page
    logger.info("No pagination detected, returning 1 page")
    return pages
