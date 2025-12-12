"""
Module tests for StartupsGalleryScraper error handling.
"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from melting.scrapers.startups_gallery.scraper import StartupsGalleryScraper


class TestScrapeJobsPageErrorHandling:
    """Test jobs page error handling (the bug we fixed)"""

    @pytest.mark.asyncio
    async def test_timeout_returns_empty_list(self):
        """Timeout waiting for jobs returns empty list, not crash"""
        scraper = StartupsGalleryScraper()

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock()
        mock_page.wait_for_selector = AsyncMock(side_effect=PlaywrightTimeoutError("Timeout"))

        result = await scraper._scrape_jobs_page(mock_page, datetime(2025, 11, 1))

        assert result == []

    @pytest.mark.asyncio
    async def test_unexpected_error_returns_empty_list(self):
        """Unexpected error returns empty list and logs error"""
        scraper = StartupsGalleryScraper()

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock()
        mock_page.wait_for_selector = AsyncMock(side_effect=Exception("Network failure"))

        result = await scraper._scrape_jobs_page(mock_page, datetime(2025, 11, 1))

        assert result == []
