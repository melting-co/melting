"""Tests for jobs/detail.py — single job content fetch routing."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ats.base import AtsMatch


class TestFetchJobContent:
    """fetch_job_content routes to ATS HTTP client or Playwright."""

    @pytest.mark.asyncio
    async def test_known_ats_url_routes_to_http_client(self):
        """ATS URL detected → uses ATS client, no Playwright."""
        ats_match = AtsMatch(ats_type="greenhouse", slug="stripe", url="https://job-boards.greenhouse.io/stripe/jobs/123")
        module = MagicMock()
        module.client.fetch_job_content = AsyncMock(return_value={
            "content": "Job description",
            "content_type": "html",
        })

        with patch("jobs.detail.registry") as mock_registry:
            mock_registry.detect.return_value = ats_match
            mock_registry.get_by_type.return_value = module

            from jobs.detail import fetch_job_content
            result = await fetch_job_content("https://job-boards.greenhouse.io/stripe/jobs/123")

        assert result["source"] == "greenhouse"
        assert result["content"] == "Job description"
        module.client.fetch_job_content.assert_awaited_once_with("https://job-boards.greenhouse.io/stripe/jobs/123")

    @pytest.mark.asyncio
    async def test_scraper_source_hint_routes_to_http_client(self):
        """Explicit scraper_source hint → uses that ATS client directly."""
        module = MagicMock()
        module.client.fetch_job_content = AsyncMock(return_value={
            "content": "Lever job",
            "content_type": "html",
        })

        with patch("jobs.detail.registry") as mock_registry:
            mock_registry.get_by_type.return_value = module

            from jobs.detail import fetch_job_content
            result = await fetch_job_content("https://jobs.lever.co/company/abc", scraper_source="lever")

        assert result["source"] == "lever"
        # Should check source hint first, not URL detection
        mock_registry.detect.assert_not_called()

    @pytest.mark.asyncio
    async def test_unknown_url_routes_to_playwright(self):
        """Unknown URL → falls back to Playwright browser."""
        mock_page = AsyncMock()
        mock_page.text_content = AsyncMock(return_value=None)

        mock_browser = AsyncMock()
        mock_browser.new_page = AsyncMock(return_value=mock_page)

        pool_cm = AsyncMock()
        pool_cm.__aenter__ = AsyncMock(return_value=mock_browser)
        pool_cm.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("jobs.detail.registry") as mock_registry,
            patch("jobs.detail.browser_pool") as mock_pool,
            patch("jobs.detail.extract_page_content", new_callable=AsyncMock) as mock_extract,
        ):
            mock_registry.detect.return_value = None
            mock_registry.get_by_type.return_value = None
            mock_pool.acquire.return_value = pool_cm
            mock_extract.return_value = {"text": "Custom page content"}

            from jobs.detail import fetch_job_content
            result = await fetch_job_content("https://custom-company.com/careers/job-123")

        assert result["source"] == "company_site"
        assert result["content"] == "Custom page content"
        assert result["content_type"] == "text"
