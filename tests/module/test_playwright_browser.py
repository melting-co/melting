import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from melting.scrapers.infrastructure.playwright_browser import PlaywrightBrowser
from melting.core.exceptions import SystemOperationException


class TestPlaywrightBrowser:
    """Unit tests for PlaywrightBrowser"""

    @pytest.mark.asyncio
    async def test_browser_initialization_and_cleanup(self):
        """Test browser lifecycle with context tracking"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_browser.version = "1.0.0"

            mock_chromium = AsyncMock()
            mock_chromium.launch = AsyncMock(return_value=mock_browser)

            mock_pw = AsyncMock()
            mock_pw.chromium = mock_chromium
            mock_pw.start = AsyncMock(return_value=mock_pw)
            mock_pw.stop = AsyncMock()

            mock_playwright.return_value = mock_pw

            # Test browser context manager
            async with PlaywrightBrowser(headless=True) as browser:
                assert browser._browser == mock_browser
                assert browser._playwright == mock_pw
                assert len(browser._contexts) == 0

            # Verify cleanup
            mock_browser.close.assert_called_once()
            mock_pw.stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_new_page_creates_context(self):
        """Test that new_page creates and tracks contexts"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            # Setup mocks
            mock_page = AsyncMock()
            mock_page.set_default_timeout = MagicMock()
            mock_page.set_default_navigation_timeout = MagicMock()

            mock_context = AsyncMock()
            mock_context.new_page = AsyncMock(return_value=mock_page)

            mock_browser = AsyncMock()
            mock_browser.version = "1.0.0"
            mock_browser.new_context = AsyncMock(return_value=mock_context)

            mock_chromium = AsyncMock()
            mock_chromium.launch = AsyncMock(return_value=mock_browser)

            mock_pw = AsyncMock()
            mock_pw.chromium = mock_chromium
            mock_pw.start = AsyncMock(return_value=mock_pw)
            mock_pw.stop = AsyncMock()

            mock_playwright.return_value = mock_pw

            async with PlaywrightBrowser() as browser:
                page = await browser.new_page()

                # Verify context was created and tracked
                assert len(browser._contexts) == 1
                assert browser._contexts[0] == mock_context
                assert page == mock_page

                # Create another page
                page2 = await browser.new_page()
                assert len(browser._contexts) == 2

            # Verify all contexts were closed
            assert mock_context.close.call_count == 2

    @pytest.mark.asyncio
    async def test_new_page_without_browser_raises_error(self):
        """Test that new_page raises error if browser not initialized"""
        browser = PlaywrightBrowser()

        with pytest.raises(RuntimeError, match="Browser not initialized"):
            await browser.new_page()

    @pytest.mark.asyncio
    async def test_rate_limiting(self):
        """Test rate limiting enforces minimum delay"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            with patch('melting.scrapers.infrastructure.playwright_browser.asyncio.sleep') as mock_sleep:
                # Setup mocks
                mock_browser = AsyncMock()
                mock_browser.version = "1.0.0"

                mock_chromium = AsyncMock()
                mock_chromium.launch = AsyncMock(return_value=mock_browser)

                mock_pw = AsyncMock()
                mock_pw.chromium = mock_chromium
                mock_pw.start = AsyncMock(return_value=mock_pw)
                mock_pw.stop = AsyncMock()

                mock_playwright.return_value = mock_pw

                async with PlaywrightBrowser(rate_limit_seconds=2.0) as browser:
                    # First call - no sleep
                    await browser.rate_limit()
                    mock_sleep.assert_not_called()

                    # Second call immediately - should sleep
                    await browser.rate_limit()
                    assert mock_sleep.called

    @pytest.mark.asyncio
    async def test_navigate_with_rate_limit_success(self):
        """Test navigate_with_rate_limit with successful navigation"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            # Setup mocks
            mock_page = AsyncMock()
            mock_page.goto = AsyncMock()

            mock_browser = AsyncMock()
            mock_browser.version = "1.0.0"

            mock_chromium = AsyncMock()
            mock_chromium.launch = AsyncMock(return_value=mock_browser)

            mock_pw = AsyncMock()
            mock_pw.chromium = mock_chromium
            mock_pw.start = AsyncMock(return_value=mock_pw)
            mock_pw.stop = AsyncMock()

            mock_playwright.return_value = mock_pw

            async with PlaywrightBrowser() as browser:
                await browser.navigate_with_rate_limit(mock_page, "https://example.com")

                # Verify goto was called
                mock_page.goto.assert_called_once_with("https://example.com")

    @pytest.mark.asyncio
    async def test_navigate_with_rate_limit_failure(self):
        """Test navigate_with_rate_limit raises SystemOperationException on failure"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            # Setup mocks
            mock_page = AsyncMock()
            mock_page.goto = AsyncMock(side_effect=Exception("Network error"))

            mock_browser = AsyncMock()
            mock_browser.version = "1.0.0"

            mock_chromium = AsyncMock()
            mock_chromium.launch = AsyncMock(return_value=mock_browser)

            mock_pw = AsyncMock()
            mock_pw.chromium = mock_chromium
            mock_pw.start = AsyncMock(return_value=mock_pw)
            mock_pw.stop = AsyncMock()

            mock_playwright.return_value = mock_pw

            async with PlaywrightBrowser() as browser:
                with pytest.raises(SystemOperationException, match="Failed to navigate to URL"):
                    await browser.navigate_with_rate_limit(mock_page, "https://example.com")

    @pytest.mark.asyncio
    async def test_custom_configuration(self):
        """Test browser with custom configuration"""
        with patch('melting.scrapers.infrastructure.playwright_browser.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_browser.version = "1.0.0"

            mock_firefox = AsyncMock()
            mock_firefox.launch = AsyncMock(return_value=mock_browser)

            mock_pw = AsyncMock()
            mock_pw.firefox = mock_firefox
            mock_pw.start = AsyncMock(return_value=mock_pw)
            mock_pw.stop = AsyncMock()

            mock_playwright.return_value = mock_pw

            custom_viewport = {"width": 375, "height": 667}
            custom_headers = {"X-Custom": "value"}

            async with PlaywrightBrowser(
                browser_type="firefox",
                viewport=custom_viewport,
                extra_http_headers=custom_headers,
                rate_limit_seconds=2.0
            ) as browser:
                assert browser.browser_type == "firefox"
                assert browser.viewport == custom_viewport
                assert browser.extra_http_headers == custom_headers
                assert browser.rate_limit_seconds == 2.0

            # Verify firefox was used
            mock_firefox.launch.assert_called_once()
