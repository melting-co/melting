# Browser automation infrastructure (Playwright)
from .pool import BrowserPool, browser_pool, MAX_CONCURRENT_BROWSERS
from .browser import PlaywrightBrowser

__all__ = [
    "BrowserPool",
    "browser_pool",
    "MAX_CONCURRENT_BROWSERS",
    "PlaywrightBrowser",
]
