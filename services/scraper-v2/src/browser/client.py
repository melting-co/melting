"""
Stealth browser lifecycle management.

Uses Patchright (patched Playwright) + browserforge for anti-bot hardening.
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

from src.browser.fingerprint import (
    fingerprint_generator,
    inject_fingerprint_scripts,
    new_context_with_fingerprint,
)
from src.config import config
from src.exceptions import ScraperException
from src.logging_config import service_logger

_STEALTH_LAUNCH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-infobars",
]


class PlaywrightBrowser:
    """Async context manager for stealth Playwright browser lifecycle."""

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

        effective_proxy_url = proxy_url or getattr(config, 'RESIDENTIAL_PROXY_URL', None)
        if effective_proxy_url and effective_proxy_url != "disabled":
            self.proxy_config = self._parse_proxy_url(effective_proxy_url)
        else:
            self.proxy_config = None

        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._contexts: List[BrowserContext] = []
        self._last_navigation_time: Optional[float] = None

        if self.proxy_config:
            service_logger.info(f"Proxy configured: {self.proxy_config['server']}")

    def _parse_proxy_url(self, proxy_url: str) -> Dict[str, Any]:
        parsed = urlparse(proxy_url)
        return {
            "server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}",
            "username": parsed.username,
            "password": parsed.password,
        }

    async def __aenter__(self) -> "PlaywrightBrowser":
        has_display = os.environ.get("DISPLAY") is not None
        headless = not has_display

        mode = "headed (Xvfb)" if has_display else "headless"
        service_logger.info(f"Launching Chrome browser ({mode})")

        self._playwright = await async_playwright().start()

        self._browser = await self._playwright.chromium.launch(
            channel="chrome",
            headless=headless,
            timeout=self.browser_timeout_ms,
            args=_STEALTH_LAUNCH_ARGS,
        )

        service_logger.info(f"Browser launched: {self._browser.version}")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        contexts_count = len(self._contexts)
        for context in self._contexts:
            try:
                await context.close()
            except Exception as e:
                service_logger.warning(f"Failed to close context: {e}")

        self._contexts.clear()
        service_logger.info(f"Closed {contexts_count} browser contexts")

        if self._browser:
            await self._browser.close()
            service_logger.info("Browser closed")

        if self._playwright:
            await self._playwright.stop()
            service_logger.info("Patchright stopped")

    async def new_page(self) -> Page:
        """Create new page with isolated context and injected fingerprint."""
        if not self._browser:
            raise RuntimeError("Browser not initialized. Use 'async with' context manager.")

        fingerprint = fingerprint_generator.generate(
            browser="chrome",
            os="linux",
        )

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

        await inject_fingerprint_scripts(page)

        page.set_default_timeout(self.page_timeout_ms)
        page.set_default_navigation_timeout(self.navigation_timeout_ms)

        service_logger.info("Created new page with fingerprint-injected context")
        return page

    async def rate_limit(self) -> None:
        """Enforce minimum delay between navigations."""
        if self._last_navigation_time is None:
            self._last_navigation_time = time.monotonic()
            return

        elapsed = time.monotonic() - self._last_navigation_time
        if elapsed < self.rate_limit_seconds:
            sleep_time = self.rate_limit_seconds - elapsed
            service_logger.info(f"Rate limiting: sleeping {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)

        self._last_navigation_time = time.monotonic()

    BOT_PROTECTION_PATTERNS = [
        "vercel security checkpoint",
        "we're verifying your browser",
        "just a moment",
        "checking your browser",
        "attention required",
        "security check",
        "please wait",
    ]

    async def _is_bot_protection_page(self, page: Page) -> bool:
        try:
            title = (await page.title()).lower()

            for pattern in self.BOT_PROTECTION_PATTERNS:
                if pattern in title:
                    service_logger.info(f"Bot protection detected in title: '{pattern}'")
                    return True

            body_text = (await page.inner_text("body")).lower()

            for pattern in self.BOT_PROTECTION_PATTERNS:
                if pattern in body_text:
                    service_logger.info(f"Bot protection detected in body: '{pattern}'")
                    return True

            return False
        except Exception as e:
            service_logger.warning(f"Bot protection check failed: {e}")
            return False

    async def _wait_for_bot_check_to_pass(
        self,
        page: Page,
        timeout_seconds: float = 15.0,
        check_interval_seconds: float = 1.0,
    ) -> bool:
        start_time = time.monotonic()

        while (time.monotonic() - start_time) < timeout_seconds:
            if not await self._is_bot_protection_page(page):
                elapsed = time.monotonic() - start_time
                service_logger.info(f"Bot protection challenge passed after {elapsed:.1f}s")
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
        """Navigate to URL with rate limiting and bot protection handling."""
        await self.rate_limit()
        try:
            await page.goto(url, **kwargs)

            if wait_for_bot_check and await self._is_bot_protection_page(page):
                service_logger.info(f"Bot protection detected on {url}, waiting for challenge to pass...")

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
            raise ScraperException(f"Failed to navigate to URL: {e}")
