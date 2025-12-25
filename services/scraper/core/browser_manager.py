"""
Browser Concurrency Manager

Controls the number of concurrent browser instances to prevent OOM errors.
Each browser instance uses ~500MB RAM, so we limit concurrency based on available memory.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from core.logging import logger


# Maximum concurrent browser instances (e2-standard-4 has 16GB RAM, each browser ~500MB)
MAX_CONCURRENT_BROWSERS = 4

# Global semaphore to limit browser instances
_browser_semaphore: Optional[asyncio.Semaphore] = None

# Track active browser count for status endpoint
_active_browsers = 0
_queued_requests = 0


def get_browser_semaphore() -> asyncio.Semaphore:
    """Get or create the browser semaphore (must be created in async context)."""
    global _browser_semaphore
    if _browser_semaphore is None:
        _browser_semaphore = asyncio.Semaphore(MAX_CONCURRENT_BROWSERS)
    return _browser_semaphore


def get_browser_status() -> dict:
    """
    Get current browser concurrency status.

    Returns:
        Dict with active, queued, max, and available counts
    """
    return {
        "active": _active_browsers,
        "queued": _queued_requests,
        "max": MAX_CONCURRENT_BROWSERS,
        "available": MAX_CONCURRENT_BROWSERS - _active_browsers
    }


@asynccontextmanager
async def acquire_browser_slot():
    """
    Acquire a browser slot from the semaphore.

    Usage:
        async with acquire_browser_slot():
            # Browser code here - guaranteed max MAX_CONCURRENT_BROWSERS running
    """
    global _active_browsers, _queued_requests

    semaphore = get_browser_semaphore()
    acquired = False

    # Track queued requests
    _queued_requests += 1
    logger.info(f"Browser slot requested (active={_active_browsers}, queued={_queued_requests})")

    try:
        async with semaphore:
            _queued_requests -= 1
            _active_browsers += 1
            acquired = True
            logger.info(f"Browser slot acquired (active={_active_browsers}, queued={_queued_requests})")
            try:
                yield
            finally:
                _active_browsers -= 1
                logger.info(f"Browser slot released (active={_active_browsers}, queued={_queued_requests})")
    except Exception:
        # Only decrement queued if we never acquired the semaphore
        if not acquired:
            _queued_requests -= 1
        raise
