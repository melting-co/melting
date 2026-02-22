"""
Stealth browser lifecycle management.

Uses Patchright (patched Playwright) + browserforge for anti-bot hardening:
- CDP leak patching (Runtime.enable, Console.enable)
- Realistic browser fingerprints (UA, WebGL, canvas, screen)
- Headed mode via Xvfb eliminates headless detection
"""

import asyncio
import os
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from patchright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)

from browser.fingerprint import (
    fingerprint_generator,
    inject_fingerprint_scripts,
    new_context_with_fingerprint,
)
from config import config
from exceptions import ScraperException
from logging_config import logger

# Stealth launch args — signals removed by Patchright:
#   --enable-automation, --disable-component-update, --disable-extensions
# We add only args necessary for Docker/VM operation + anti-detection.
_STEALTH_LAUNCH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-infobars",
]


class PlaywrightBrowser:
    """
    Async context manager for stealth Playwright browser lifecycle.

    Manages:
    - Browser launch/close with Patchright (CDP leak patches)
    - Context creation with browserforge fingerprint injection
    - Rate limiting between navigations
    - Bot protection detection and wait

    Usage:
        async with PlaywrightBrowser() as browser:
            page = await browser.new_page()
            await page.goto("https://example.com")
            content = await extract_page_content(page)
    """

    def __init__(
        self,
        browser_timeout_ms: int = 120000,
        page_timeout_ms: int = 30000,
        navigation_timeout_ms: int = 60000,
        rate_limit_seconds: float = 1.0,
        proxy_url: Optional[str] = None,
    ):
        self.browser_timeout_ms = browser_timeout_ms
        self.page_timeout_ms = page_timeout_ms
        self.navigation_timeout_ms = navigation_timeout_ms
        self.rate_limit_seconds = rate_limit_seconds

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
        """Parse proxy URL (http://user:pass@host:port) into Patchright proxy config."""
        parsed = urlparse(proxy_url)
        return {
            "server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}",
            "username": parsed.username,
            "password": parsed.password,
        }

    async def __aenter__(self) -> "PlaywrightBrowser":
        """Start Patchright and launch Chrome with stealth configuration."""
        # Use headed mode when a display is available (Xvfb in Docker)
        has_display = os.environ.get("DISPLAY") is not None
        headless = not has_display

        mode = "headed (Xvfb)" if has_display else "headless"
        logger.info(f"Launching Chrome browser ({mode})")

        self._playwright = await async_playwright().start()

        self._browser = await self._playwright.chromium.launch(
            channel="chrome",
            headless=headless,
            timeout=self.browser_timeout_ms,
            args=_STEALTH_LAUNCH_ARGS,
        )

        logger.info(f"Browser launched: {self._browser.version}")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close browser and stop Patchright."""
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
            logger.info("Patchright stopped")

    async def new_page(self) -> Page:
        """
        Create new page with isolated context and injected fingerprint.

        Each page gets a unique, statistically realistic browser fingerprint
        (UA, viewport, WebGL, canvas, screen, plugins) via browserforge.

        Returns:
            Page with stealth context

        Raises:
            RuntimeError: If browser not initialized
        """
        if not self._browser:
            raise RuntimeError("Browser not initialized. Use 'async with' context manager.")

        # Generate a realistic fingerprint matching Chrome on Linux
        fingerprint = fingerprint_generator.generate(
            browser="chrome",
            os="linux",
        )

        # Create context with fingerprint injection.
        # Overrides UA, viewport, WebGL, canvas, screen, HTTP headers, etc.
        # via init script — no stealth_async() needed.
        context_kwargs = {
            "fingerprint": fingerprint,
            "ignore_https_errors": True,
            "timezone_id": "America/New_York",
            "locale": "en-US",
        }
        if self.proxy_config:
            context_kwargs["proxy"] = self.proxy_config

        context = await new_context_with_fingerprint(self._browser, **context_kwargs)
        self._contexts.append(context)

        page = await context.new_page()

        # Inject fingerprint JS overrides via CDP (must happen before navigation).
        # Uses CDP instead of add_init_script which breaks Chrome DNS on macOS.
        await inject_fingerprint_scripts(page)

        # Set default timeouts
        page.set_default_timeout(self.page_timeout_ms)
        page.set_default_navigation_timeout(self.navigation_timeout_ms)

        logger.info("Created new page with fingerprint-injected context")
        return page

    async def rate_limit(self) -> None:
        """Enforce minimum delay between navigations."""
        if self._last_navigation_time is None:
            self._last_navigation_time = time.monotonic()
            return

        elapsed = time.monotonic() - self._last_navigation_time
        if elapsed < self.rate_limit_seconds:
            sleep_time = self.rate_limit_seconds - elapsed
            logger.info(f"Rate limiting: sleeping {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)

        self._last_navigation_time = time.monotonic()

    # Bot protection patterns — if page title/content matches, we're on a challenge page
    BOT_PROTECTION_PATTERNS = [
        # Vercel
        "vercel security checkpoint",
        "we're verifying your browser",
        # Cloudflare
        "just a moment",
        "checking your browser",
        "attention required",
        # Generic
        "security check",
        "please wait",
    ]

    async def _is_bot_protection_page(self, page: Page) -> bool:
        """Check if current page is a bot protection/challenge page."""
        try:
            title = (await page.title()).lower()

            for pattern in self.BOT_PROTECTION_PATTERNS:
                if pattern in title:
                    logger.info(f"Bot protection detected in title: '{pattern}'")
                    return True

            body_text = (await page.inner_text("body")).lower()

            for pattern in self.BOT_PROTECTION_PATTERNS:
                if pattern in body_text:
                    logger.info(f"Bot protection detected in body: '{pattern}'")
                    return True

            return False
        except Exception as e:
            logger.warning(f"Bot protection check failed: {e}")
            return False

    async def _wait_for_bot_check_to_pass(
        self,
        page: Page,
        timeout_seconds: float = 15.0,
        check_interval_seconds: float = 1.0,
    ) -> bool:
        """
        Wait for bot protection challenge to auto-resolve.

        Returns True if challenge passed, False if still blocked after timeout.
        """
        start_time = time.monotonic()

        while (time.monotonic() - start_time) < timeout_seconds:
            if not await self._is_bot_protection_page(page):
                elapsed = time.monotonic() - start_time
                logger.info(f"Bot protection challenge passed after {elapsed:.1f}s")
                return True

            await asyncio.sleep(check_interval_seconds)

        return False

    async def navigate_with_rate_limit(
        self,
        page: Page,
        url: str,
        wait_for_bot_check: bool = True,
        bot_check_timeout: float = 15.0,
        wait_for_js: bool = True,
        js_wait_seconds: float = 2.0,
        **kwargs,
    ) -> None:
        """
        Navigate to URL with rate limiting and bot protection handling.

        Raises:
            ScraperException: If navigation fails or bot protection doesn't resolve
        """
        await self.rate_limit()
        try:
            await page.goto(url, **kwargs)

            if wait_for_bot_check and await self._is_bot_protection_page(page):
                logger.info(f"Bot protection detected on {url}, waiting for challenge to pass...")

                if not await self._wait_for_bot_check_to_pass(page, timeout_seconds=bot_check_timeout):
                    raise ScraperException(
                        f"Bot protection did not resolve after {bot_check_timeout}s. "
                        f"Site may require manual intervention or different approach."
                    )

            if wait_for_js:
                await page.wait_for_timeout(int(js_wait_seconds * 1000))

        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException("Failed to navigate to URL", e)
