"""Discovery router tests (browser path and error handling)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.discovery.models import DiscoveryResult, ExtractedJob, LLMExtractionResult
from src.discovery.router import discover_jobs
from src.exceptions import BrowserException, LLMException, ScraperException


class TestDiscoveryRouter:
    """Tests for two-path routing."""

    @pytest.mark.asyncio
    async def test_non_ats_triggers_browser_path(self):
        """Non-ATS careers page triggers browser + LLM extraction."""
        url = "https://example.com/careers"
        company_name = "Example Corp"

        mock_result = DiscoveryResult(
            career_page_url=url,
            jobs=[
                ExtractedJob(
                    title="Software Engineer",
                    application_url="https://example.com/jobs/123",
                )
            ],
            source="company_site",
            pages_scraped=1,
        )

        with patch("src.discovery.router.discover_via_browser", new_callable=AsyncMock) as mock_browser:
            mock_browser.return_value = mock_result

            result = await discover_jobs(url, company_name)

            mock_browser.assert_called_once_with(url, company_name)
            assert result.source == "company_site"
            assert len(result.jobs) == 1

    @pytest.mark.asyncio
    async def test_ats_url_skips_browser(self):
        """ATS URL uses HTTP client directly (no browser)."""
        url = "https://boards.greenhouse.io/testcompany"
        company_name = "Test Company"

        with patch("src.discovery.router.discover_via_browser") as mock_browser:
            with patch("src.ats.greenhouse.client.fetch_jobs", new_callable=AsyncMock) as mock_fetch:
                mock_fetch.return_value = {
                    "jobs": [{"title": "Engineer", "absolute_url": "https://...", "location": None}],
                    "total_jobs": 1,
                }

                result = await discover_jobs(url, company_name)

                mock_browser.assert_not_called()
                assert result.source == "greenhouse"


class TestBrowserPath:
    """Tests for browser-based discovery."""

    @pytest.mark.asyncio
    async def test_browser_extracts_and_llm_parses(self):
        """Browser extracts links from page and LLM parses them into jobs."""
        from src.discovery.browser import discover_via_browser

        url = "https://example.com/careers"
        company_name = "Example Corp"

        mock_pages = [{"links": ["https://example.com/jobs/1"], "text": "Jobs"}]
        mock_extraction = LLMExtractionResult(
            jobs=[
                ExtractedJob(
                    title="Software Engineer",
                    application_url="https://example.com/jobs/1",
                )
            ]
        )

        with patch("src.discovery.browser.browser_pool") as mock_pool:
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.navigate_with_rate_limit = AsyncMock()

            mock_ctx = AsyncMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_pool.acquire = MagicMock(return_value=mock_ctx)

            with patch("src.discovery.browser.paginate_and_collect_pages", new_callable=AsyncMock) as mock_paginate:
                mock_paginate.return_value = (mock_pages, False)

                with patch("src.discovery.browser.extract_jobs_from_pages", new_callable=AsyncMock) as mock_extract:
                    mock_extract.return_value = mock_extraction

                    result = await discover_via_browser(url, company_name)

                    assert result.source == "company_site"
                    assert len(result.jobs) == 1
                    assert result.jobs[0].title == "Software Engineer"

    @pytest.mark.asyncio
    async def test_pagination_limit_sets_flag(self):
        """Pagination stops at 20 pages and sets pagination_limited flag."""
        from src.discovery.browser import discover_via_browser

        url = "https://example.com/careers"
        company_name = "Example Corp"

        mock_pages = [{"links": [], "text": ""}] * 20
        mock_extraction = LLMExtractionResult(jobs=[])

        with patch("src.discovery.browser.browser_pool") as mock_pool:
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.navigate_with_rate_limit = AsyncMock()

            mock_ctx = AsyncMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_pool.acquire = MagicMock(return_value=mock_ctx)

            with patch("src.discovery.browser.paginate_and_collect_pages", new_callable=AsyncMock) as mock_paginate:
                mock_paginate.return_value = (mock_pages, True)  # pagination_limited=True

                with patch("src.discovery.browser.extract_jobs_from_pages", new_callable=AsyncMock) as mock_extract:
                    mock_extract.return_value = mock_extraction

                    result = await discover_via_browser(url, company_name)

                    assert result.pagination_limited is True
                    assert result.pages_scraped == 20


class TestErrorHandling:
    """Tests for error handling."""

    @pytest.mark.asyncio
    async def test_browser_timeout_produces_exception(self):
        """Browser timeout produces BrowserException."""
        from src.discovery.browser import discover_via_browser

        url = "https://example.com/careers"
        company_name = "Example Corp"

        with patch("src.discovery.browser.browser_pool") as mock_pool:
            mock_ctx = AsyncMock()
            mock_ctx.__aenter__ = AsyncMock(side_effect=TimeoutError("Browser timeout"))
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_pool.acquire = MagicMock(return_value=mock_ctx)

            with pytest.raises(BrowserException) as exc_info:
                await discover_via_browser(url, company_name)

            assert "Browser discovery failed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_llm_extraction_failure_produces_exception(self):
        """LLM extraction failure produces exception."""
        from src.discovery.browser import discover_via_browser

        url = "https://example.com/careers"
        company_name = "Example Corp"

        mock_pages = [{"links": ["https://example.com/jobs/1"], "text": "Jobs"}]

        with patch("src.discovery.browser.browser_pool") as mock_pool:
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.navigate_with_rate_limit = AsyncMock()

            mock_ctx = AsyncMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_pool.acquire = MagicMock(return_value=mock_ctx)

            with patch("src.discovery.browser.paginate_and_collect_pages", new_callable=AsyncMock) as mock_paginate:
                mock_paginate.return_value = (mock_pages, False)

                with patch("src.discovery.browser.extract_jobs_from_pages", new_callable=AsyncMock) as mock_extract:
                    mock_extract.side_effect = Exception("OpenAI API error")

                    with pytest.raises(BrowserException) as exc_info:
                        await discover_via_browser(url, company_name)

                    assert "Browser discovery failed" in str(exc_info.value)


class TestAlternativeSourcesFallback:
    """Tests for alternative_sources fallback behavior."""

    @pytest.mark.asyncio
    async def test_fallback_to_alternative_when_primary_fails(self):
        """Falls back to alternative_sources when primary URL fails."""
        primary_url = "https://broken.com/careers"
        alternative_url = "https://boards.greenhouse.io/testcompany"
        company_name = "Test Company"

        with patch("src.discovery.router._discover_from_url", new_callable=AsyncMock) as mock_discover:
            # Primary fails, alternative succeeds
            mock_discover.side_effect = [
                ScraperException("Primary URL failed"),
                DiscoveryResult(
                    jobs=[ExtractedJob(title="Engineer", application_url="https://...")],
                    source="greenhouse",
                    pages_scraped=1,
                ),
            ]

            result = await discover_jobs(
                primary_url,
                company_name,
                alternative_sources=[alternative_url],
            )

            assert result.career_page_url == alternative_url
            assert result.source == "greenhouse"
            assert len(result.jobs) == 1
            assert mock_discover.call_count == 2

    @pytest.mark.asyncio
    async def test_career_page_url_set_to_working_url(self):
        """career_page_url is always set to the URL that worked."""
        primary_url = "https://example.com/careers"
        company_name = "Example Corp"

        mock_result = DiscoveryResult(
            jobs=[ExtractedJob(title="Engineer", application_url="https://...")],
            source="company_site",
            pages_scraped=1,
        )

        with patch("src.discovery.router._discover_from_url", new_callable=AsyncMock) as mock_discover:
            mock_discover.return_value = mock_result

            result = await discover_jobs(primary_url, company_name)

            assert result.career_page_url == primary_url

    @pytest.mark.asyncio
    async def test_all_urls_failing_raises_exception(self):
        """Raises ScraperException when all URLs fail."""
        primary_url = "https://broken1.com/careers"
        alt1 = "https://broken2.com/careers"
        alt2 = "https://broken3.com/careers"
        company_name = "Test Company"

        with patch("src.discovery.router._discover_from_url", new_callable=AsyncMock) as mock_discover:
            mock_discover.side_effect = ScraperException("URL failed")

            with pytest.raises(ScraperException) as exc_info:
                await discover_jobs(
                    primary_url,
                    company_name,
                    alternative_sources=[alt1, alt2],
                )

            assert "All URLs failed" in str(exc_info.value)
            assert mock_discover.call_count == 3

    @pytest.mark.asyncio
    async def test_stops_on_first_success(self):
        """Stops trying URLs after first success."""
        primary_url = "https://example.com/careers"
        alt1 = "https://alt1.com/careers"
        alt2 = "https://alt2.com/careers"
        company_name = "Test Company"

        mock_result = DiscoveryResult(
            jobs=[ExtractedJob(title="Engineer", application_url="https://...")],
            source="company_site",
            pages_scraped=1,
        )

        with patch("src.discovery.router._discover_from_url", new_callable=AsyncMock) as mock_discover:
            mock_discover.return_value = mock_result

            result = await discover_jobs(
                primary_url,
                company_name,
                alternative_sources=[alt1, alt2],
            )

            # Only primary URL tried since it succeeded
            assert mock_discover.call_count == 1
            assert result.career_page_url == primary_url
