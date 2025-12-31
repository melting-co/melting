"""
Playwright browser lifecycle management.

Simplified for GCE deployment - runs Chromium locally (no Browserless).
"""

import asyncio
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)
from playwright_stealth import stealth_async

from core.infrastructure.config import config
from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger


class PlaywrightBrowser:
    """
    Async context manager for Playwright browser lifecycle.

    Manages:
    - Browser launch/close
    - Context creation with isolation
    - Rate limiting between navigations
    - Timeout configuration

    Usage:
        async with PlaywrightBrowser() as browser:
            page = await browser.new_page()
            await page.goto("https://example.com")
            content = await extract_page_content(page)
    """

    def __init__(
        self,
        headless: bool = True,
        browser_type: str = "chromium",
        browser_timeout_ms: int = 120000,
        page_timeout_ms: int = 30000,
        navigation_timeout_ms: int = 60000,
        rate_limit_seconds: float = 1.0,
        user_agent: Optional[str] = None,
        viewport: Optional[Dict[str, int]] = None,
        extra_http_headers: Optional[Dict[str, str]] = None,
        proxy_url: Optional[str] = None
    ):
        """
        Initialize browser configuration.

        Args:
            headless: Run browser in headless mode
            browser_type: Browser engine ('chromium', 'firefox', 'webkit')
            browser_timeout_ms: Browser launch timeout
            page_timeout_ms: Default timeout for page actions
            navigation_timeout_ms: Timeout for page navigation
            rate_limit_seconds: Minimum delay between page navigations
            user_agent: Custom user agent string (None = browser default)
            viewport: Viewport size {'width': 1920, 'height': 1080}
            extra_http_headers: Default headers for all requests
            proxy_url: Residential proxy URL (http://user:pass@host:port)
        """
        self.headless = headless
        self.browser_type = browser_type
        self.browser_timeout_ms = browser_timeout_ms
        self.page_timeout_ms = page_timeout_ms
        self.navigation_timeout_ms = navigation_timeout_ms
        self.rate_limit_seconds = rate_limit_seconds
        self.user_agent = user_agent
        self.viewport = viewport or {"width": 1920, "height": 1080}
        self.extra_http_headers = extra_http_headers or {}

        # Use proxy from config if available (set to "disabled" to skip)
        effective_proxy_url = proxy_url or config.RESIDENTIAL_PROXY_URL
        if effective_proxy_url and effective_proxy_url != "disabled":
            self.proxy_config = self._parse_proxy_url(effective_proxy_url)
        else:
            self.proxy_config = None

        # Internal state
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._contexts: List[BrowserContext] = []
        self._last_navigation_time: Optional[float] = None

        if self.proxy_config:
            logger.info(f"Proxy configured: {self.proxy_config['server']}")

    def _parse_proxy_url(self, proxy_url: str) -> Dict[str, Any]:
        """
        Parse proxy URL into Playwright proxy config.

        Args:
            proxy_url: URL in format http://user:pass@host:port

        Returns:
            Playwright proxy config dict
        """
        parsed = urlparse(proxy_url)
        return {
            "server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}",
            "username": parsed.username,
            "password": parsed.password,
        }

    async def __aenter__(self) -> "PlaywrightBrowser":
        """Start Playwright and launch browser."""
        logger.info(f"Launching {self.browser_type} browser (headless={self.headless})")

        self._playwright = await async_playwright().start()

        # Select browser type
        browser_type = getattr(self._playwright, self.browser_type)

        # Launch browser locally (GCE VM has Chromium installed)
        self._browser = await browser_type.launch(
            headless=self.headless,
            timeout=self.browser_timeout_ms,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--single-process",
            ]
        )

        logger.info(f"Browser launched: {self._browser.version}")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close browser and stop Playwright."""
        # Close all contexts first to prevent memory leaks
        contexts_count = len(self._contexts)
        for context in self._contexts:
            try:
                await context.close()
            except Exception as e:
                logger.warning(f"Failed to close context: {e}")

        self._contexts.clear()
        logger.info(f"Closed {contexts_count} browser contexts")

        if self._browser:
            await self._browser.close()
            logger.info("Browser closed")

        if self._playwright:
            await self._playwright.stop()
            logger.info("Playwright stopped")

    async def new_page(
        self,
        user_agent: Optional[str] = None,
        extra_http_headers: Optional[Dict[str, str]] = None,
        viewport: Optional[Dict[str, int]] = None
    ) -> Page:
        """
        Create new page with isolated context.

        Args:
            user_agent: Override default user agent
            extra_http_headers: Override/add default headers
            viewport: Override default viewport

        Returns:
            Page: New page with configured context

        Raises:
            RuntimeError: If browser not initialized
        """
        if not self._browser:
            raise RuntimeError("Browser not initialized. Use 'async with' context manager.")

        # Create isolated context
        context = await self._browser.new_context(
            user_agent=user_agent or self.user_agent,
            extra_http_headers=extra_http_headers or self.extra_http_headers,
            viewport=viewport or self.viewport,
            ignore_https_errors=True,
            proxy=self.proxy_config,
        )

        # Track context for cleanup
        self._contexts.append(context)

        # Create page from context
        page = await context.new_page()

        # Apply stealth to avoid bot detection (hides webdriver, etc.)
        await stealth_async(page)

        # Set default timeouts
        page.set_default_timeout(self.page_timeout_ms)
        page.set_default_navigation_timeout(self.navigation_timeout_ms)

        logger.info(f"Created new page with context (viewport={self.viewport})")
        return page

    async def rate_limit(self) -> None:
        """
        Enforce minimum delay between navigations.

        Call this before navigating to a new page to respect rate limits.
        """
        if self._last_navigation_time is None:
            self._last_navigation_time = time.monotonic()
            return

        elapsed = time.monotonic() - self._last_navigation_time
        if elapsed < self.rate_limit_seconds:
            sleep_time = self.rate_limit_seconds - elapsed
            logger.info(f"Rate limiting: sleeping {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)

        self._last_navigation_time = time.monotonic()

    async def navigate_with_rate_limit(self, page: Page, url: str, **kwargs) -> None:
        """
        Navigate to URL with automatic rate limiting.

        Args:
            page: Page to navigate
            url: Target URL
            **kwargs: Additional arguments for page.goto()

        Raises:
            ScraperException: If navigation fails
        """
        await self.rate_limit()
        try:
            await page.goto(url, **kwargs)
        except Exception as e:
            raise ScraperException("Failed to navigate to URL", e)
