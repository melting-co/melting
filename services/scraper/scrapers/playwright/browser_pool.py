"""
Unified Browser Pool

Combines concurrency management (semaphore) with browser lifecycle.
Acquiring from the pool gives you a browser instance that's automatically
cleaned up when released.

Usage:
    from scrapers.playwright.browser_pool import browser_pool

    async with browser_pool.acquire() as browser:
        page = await browser.new_page()
        await page.goto("https://example.com")
        # Browser is released when context exits
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from core.infrastructure.logging import logger

from .playwright_browser import PlaywrightBrowser


# Maximum concurrent browser instances (e2-standard-4 has 16GB RAM, each browser ~500MB)
MAX_CONCURRENT_BROWSERS = 4


class BrowserPool:
    """
    Manages a pool of browser instances with concurrency limits.

    Combines:
    - Semaphore-based concurrency control (max N browsers)
    - Browser lifecycle management (launch/close)
    - Status tracking for monitoring
    """

    def __init__(self, max_concurrent: int = MAX_CONCURRENT_BROWSERS):
        self.max_concurrent = max_concurrent
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._active = 0
        self._queued = 0

    def _get_semaphore(self) -> asyncio.Semaphore:
        """Get or create the semaphore (must be created in async context)."""
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)
        return self._semaphore

    def get_status(self) -> dict:
        """Get current pool status for monitoring."""
        return {
            "active": self._active,
            "queued": self._queued,
            "max": self.max_concurrent,
            "available": self.max_concurrent - self._active,
        }

    @asynccontextmanager
    async def acquire(self, **browser_kwargs) -> PlaywrightBrowser:
        """
        Acquire a browser from the pool.

        Blocks if all slots are in use. Browser is automatically closed
        when the context exits.

        Args:
            **browser_kwargs: Arguments passed to PlaywrightBrowser()

        Yields:
            PlaywrightBrowser instance ready for use

        Usage:
            async with browser_pool.acquire() as browser:
                page = await browser.new_page()
                await page.goto(url)
        """
        semaphore = self._get_semaphore()
        acquired = False

        self._queued += 1
        logger.info(f"Browser requested (active={self._active}, queued={self._queued})")

        try:
            async with semaphore:
                self._queued -= 1
                self._active += 1
                acquired = True
                logger.info(f"Browser slot acquired (active={self._active}, queued={self._queued})")

                try:
                    async with PlaywrightBrowser(**browser_kwargs) as browser:
                        yield browser
                finally:
                    self._active -= 1
                    logger.info(f"Browser released (active={self._active}, queued={self._queued})")

        except Exception:
            if not acquired:
                self._queued -= 1
            raise


# Singleton instance
browser_pool = BrowserPool()
