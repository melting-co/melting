import logging

from playwright.async_api import Page, TimeoutError

from melting.core.exceptions import SystemOperationException

logger = logging.getLogger(__name__)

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
            logger.debug(f"Clicked load more button (page {i + 2})")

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
        logger.debug(f"Navigating to page {page_num}: {url}")

        try:
            await page.goto(url, wait_until='networkidle')
            pages_loaded += 1

            # Check if page is empty
            if stop_on_empty:
                body_text = await page.inner_text('body')
                if len(body_text.strip()) < 100:  # Arbitrary threshold
                    logger.debug(f"Page {page_num} appears empty, stopping")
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
        logger.debug(f"Scrolled to bottom (scroll {i + 1})")

        # Wait for content to load
        await page.wait_for_timeout(scroll_delay_ms)

        # Check if new content loaded
        new_height = await page.evaluate('document.body.scrollHeight')

        if new_height == previous_height:
            logger.debug(f"No new content after scroll {i + 1}, stopping")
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
            logger.debug(f"Loaded page {pages_loaded}")

        except Exception as e:
            raise SystemOperationException("Pagination failed", e)

    logger.info(f"Loaded {pages_loaded} pages total")
    return pages_loaded
