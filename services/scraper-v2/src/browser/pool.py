"""
Browser Pool.

Manages browser instances with concurrency limits via semaphore.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from src.config import config
from src.logging_config import service_logger

from .client import PlaywrightBrowser


class BrowserPool:
    """Manages a pool of browser instances with concurrency limits."""

    def __init__(self, max_concurrent: int | None = None):
        self.max_concurrent = max_concurrent or config.MAX_BROWSERS
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._active = 0
        self._queued = 0

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)
        return self._semaphore

    def get_stats(self) -> dict:
        return {
            "active": self._active,
            "queued": self._queued,
            "max": self.max_concurrent,
            "available": self.max_concurrent - self._active,
        }

    async def start(self) -> None:
        """Initialize the pool (called during app startup)."""
        self._semaphore = asyncio.Semaphore(self.max_concurrent)
        service_logger.info(f"Browser pool started (max_concurrent={self.max_concurrent})")

    async def shutdown(self) -> None:
        """Shutdown the pool (called during app shutdown)."""
        service_logger.info("Browser pool shutdown")

    @asynccontextmanager
    async def acquire(self, **browser_kwargs):
        """
        Acquire a browser from the pool.

        Blocks if all slots are in use. Browser is automatically closed
        when the context exits.
        """
        semaphore = self._get_semaphore()
        acquired = False

        self._queued += 1
        service_logger.info(f"Browser requested (active={self._active}, queued={self._queued})")

        try:
            async with semaphore:
                self._queued -= 1
                self._active += 1
                acquired = True
                service_logger.info(f"Browser slot acquired (active={self._active}, queued={self._queued})")

                try:
                    async with PlaywrightBrowser(**browser_kwargs) as browser:
                        yield browser
                finally:
                    self._active -= 1
                    service_logger.info(f"Browser released (active={self._active}, queued={self._queued})")

        except Exception:
            if not acquired:
                self._queued -= 1
            raise


browser_pool = BrowserPool()
