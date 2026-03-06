"""Browser automation with Playwright."""

from .client import PlaywrightBrowser
from .extractor import extract_page_content
from .pagination import paginate_and_collect_pages
from .pool import BrowserPool, browser_pool

__all__ = [
    "PlaywrightBrowser",
    "BrowserPool",
    "browser_pool",
    "extract_page_content",
    "paginate_and_collect_pages",
]
