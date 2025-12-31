"""
Unit tests for job_fetcher.py

Tests:
- Smart routing: ATS URL -> API client (no browser)
- Smart routing: Custom URL -> Playwright browser
- Redirect fallback: ATS redirect -> browser scraping
- Job normalization for each ATS
"""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@asynccontextmanager
async def mock_browser_acquire():
    """Mock async context manager for browser_pool.acquire()."""
    mock_browser = MagicMock()
    yield mock_browser


class TestSmartRouting:
    """Test job_fetcher routes to correct client based on URL."""

    @pytest.mark.asyncio
    async def test_ashby_url_uses_api_not_browser(self):
        """Ashby URL routes to API client, not browser."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "ramp.com",
            "company_name": "Ramp",
            "career_page_url": "https://jobs.ashbyhq.com/ramp",
        }

        # Mock the ashby_client
        mock_result = {
            "jobs": [{"title": "Engineer", "hostedUrl": "https://jobs.ashbyhq.com/ramp/123"}],
            "total_jobs": 1,
        }

        mock_fetch_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.ashby_client.ashby_client.fetch_jobs", mock_fetch_jobs):
            with patch("scrapers.playwright.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_company_jobs(payload)

        # Verify API was called
        mock_fetch_jobs.assert_called_once()

        # Verify result
        assert result["source"] == "ashby"
        assert len(result["jobs"]) == 1

    @pytest.mark.asyncio
    async def test_lever_url_uses_api_not_browser(self):
        """Lever URL routes to API client, not browser."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "prismic.io",
            "company_name": "Prismic",
            "career_page_url": "https://jobs.lever.co/prismic",
        }

        mock_result = {
            "jobs": [{"title": "Designer", "absolute_url": "https://jobs.lever.co/prismic/123"}],
            "total_jobs": 1,
        }

        mock_fetch_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.lever_client.lever_client.fetch_jobs", mock_fetch_jobs):
            with patch("scrapers.playwright.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_company_jobs(payload)

        mock_fetch_jobs.assert_called_once()
        assert result["source"] == "lever"

    @pytest.mark.asyncio
    async def test_greenhouse_url_uses_api_not_browser(self):
        """Greenhouse URL routes to API client, not browser."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "olipop.com",
            "company_name": "Olipop",
            "career_page_url": "https://job-boards.greenhouse.io/olipop",
        }

        mock_result = {
            "jobs": [{"title": "Manager", "absolute_url": "https://...", "location": {"name": "NY"}}],
            "total_jobs": 1,
        }

        mock_fetch_all_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.greenhouse_client.greenhouse_client.fetch_all_jobs", mock_fetch_all_jobs):
            with patch("scrapers.playwright.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_company_jobs(payload)

        mock_fetch_all_jobs.assert_called_once()
        assert result["source"] == "greenhouse"

    @pytest.mark.asyncio
    async def test_custom_url_uses_browser(self):
        """Custom career page URL uses Playwright browser."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "stripe.com",
            "company_name": "Stripe",
            "career_page_url": "https://stripe.com/jobs",
        }

        mock_scrape_result = MagicMock()
        mock_scrape_result.jobs = [MagicMock(model_dump=lambda: {"title": "Engineer"})]
        mock_scrape_result.career_page_url = "https://stripe.com/jobs"

        browser_acquired = False

        @asynccontextmanager
        async def track_browser_acquire():
            nonlocal browser_acquired
            browser_acquired = True
            mock_browser = MagicMock()
            yield mock_browser

        with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
            mock_pool.acquire = track_browser_acquire

            with patch(
                "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                new_callable=AsyncMock,
                return_value=mock_scrape_result,
            ):
                result = await fetch_company_jobs(payload)

        assert browser_acquired is True
        assert result["source"] == "company_site"

    @pytest.mark.asyncio
    async def test_no_career_url_api_discovery_success(self):
        """No career URL triggers API discovery - returns jobs if ATS found."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "ditto.com",
            "company_name": "Ditto",
            # No career_page_url - triggers API discovery
        }

        browser_acquired = False

        @asynccontextmanager
        async def track_browser_acquire():
            nonlocal browser_acquired
            browser_acquired = True
            yield MagicMock()

        # Mock _discover_via_api to return found jobs
        mock_discovered = (
            "ashby",
            "https://jobs.ashbyhq.com/ditto",
            [
                {"title": "Engineer", "application_url": "https://jobs.ashbyhq.com/ditto/123"},
                {"title": "Designer", "application_url": "https://jobs.ashbyhq.com/ditto/456"},
            ],
        )

        with patch("core.job_fetching.job_fetcher._discover_via_api", new_callable=AsyncMock, return_value=mock_discovered):
            with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire
                result = await fetch_company_jobs(payload)

        # API discovery found Ashby - no browser needed
        assert browser_acquired is False
        assert result["source"] == "ashby"
        assert len(result["jobs"]) == 2
        assert result["career_page_url"] == "https://jobs.ashbyhq.com/ditto"

    @pytest.mark.asyncio
    async def test_no_career_url_api_discovery_fails_uses_browser(self):
        """No career URL + API discovery fails -> falls back to browser."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "newcompany.com",
            "company_name": "New Company",
            # No career_page_url
        }

        mock_scrape_result = MagicMock()
        mock_scrape_result.jobs = []
        mock_scrape_result.career_page_url = "https://newcompany.com/careers"

        browser_acquired = False

        @asynccontextmanager
        async def track_browser_acquire():
            nonlocal browser_acquired
            browser_acquired = True
            yield MagicMock()

        # Discovery returns None - no ATS found
        with patch("core.job_fetching.job_fetcher._discover_via_api", new_callable=AsyncMock, return_value=None):
            with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    new_callable=AsyncMock,
                    return_value=mock_scrape_result,
                ):
                    result = await fetch_company_jobs(payload)

        assert browser_acquired is True
        assert result["source"] == "company_site"


class TestRedirectFallback:
    """Test fallback to browser scraping when ATS redirects."""

    @pytest.mark.asyncio
    async def test_greenhouse_redirect_falls_back_to_browser(self):
        """Greenhouse redirect triggers browser fallback."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "figma.com",
            "company_name": "Figma",
            "career_page_url": "https://job-boards.greenhouse.io/figma",
        }

        # Browser scraping result
        mock_scrape_result = MagicMock()
        mock_scrape_result.jobs = [
            MagicMock(model_dump=lambda: {"title": "Product Designer"}),
            MagicMock(model_dump=lambda: {"title": "Software Engineer"}),
        ]
        mock_scrape_result.career_page_url = "https://www.figma.com/careers/"

        browser_acquired = False
        scrape_url_used = None

        @asynccontextmanager
        async def track_browser_acquire():
            nonlocal browser_acquired
            browser_acquired = True
            yield MagicMock()

        async def mock_scrape_with_browser(domain, company_name, browser, career_page_url):
            nonlocal scrape_url_used
            scrape_url_used = career_page_url
            return mock_scrape_result

        # Greenhouse returns redirect
        mock_result = {
            "jobs": [],
            "total_jobs": 0,
            "redirected_to": "https://www.figma.com/careers/",
        }

        mock_fetch_all_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.greenhouse_client.greenhouse_client.fetch_all_jobs", mock_fetch_all_jobs):
            with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_company_jobs(payload)

        # Verify browser was used with redirect URL
        assert browser_acquired is True
        assert scrape_url_used == "https://www.figma.com/careers/"

        # Verify result
        assert result["source"] == "company_site"
        assert len(result["jobs"]) == 2
        assert result["career_page_url"] == "https://www.figma.com/careers/"

    @pytest.mark.asyncio
    async def test_ashby_redirect_falls_back_to_browser(self):
        """Ashby redirect triggers browser fallback."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "company.com",
            "company_name": "Company",
            "career_page_url": "https://jobs.ashbyhq.com/company",
        }

        mock_scrape_result = MagicMock()
        mock_scrape_result.jobs = []
        mock_scrape_result.career_page_url = "https://company.com/careers/"

        scrape_url_used = None

        @asynccontextmanager
        async def mock_acquire():
            yield MagicMock()

        async def mock_scrape_with_browser(domain, company_name, browser, career_page_url):
            nonlocal scrape_url_used
            scrape_url_used = career_page_url
            return mock_scrape_result

        # Ashby returns redirect
        mock_result = {
            "jobs": [],
            "total_jobs": 0,
            "redirected_to": "https://company.com/careers/",
        }

        mock_fetch_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.ashby_client.ashby_client.fetch_jobs", mock_fetch_jobs):
            with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = mock_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_company_jobs(payload)

        assert scrape_url_used == "https://company.com/careers/"
        assert result["source"] == "company_site"

    @pytest.mark.asyncio
    async def test_lever_redirect_falls_back_to_browser(self):
        """Lever redirect triggers browser fallback."""
        from core.job_fetching.job_fetcher import fetch_company_jobs

        payload = {
            "domain": "startup.io",
            "company_name": "Startup",
            "career_page_url": "https://jobs.lever.co/startup",
        }

        mock_scrape_result = MagicMock()
        mock_scrape_result.jobs = [MagicMock(model_dump=lambda: {"title": "CTO"})]
        mock_scrape_result.career_page_url = "https://startup.io/jobs/"

        scrape_url_used = None

        @asynccontextmanager
        async def mock_acquire():
            yield MagicMock()

        async def mock_scrape_with_browser(domain, company_name, browser, career_page_url):
            nonlocal scrape_url_used
            scrape_url_used = career_page_url
            return mock_scrape_result

        # Lever returns redirect
        mock_result = {
            "jobs": [],
            "total_jobs": 0,
            "redirected_to": "https://startup.io/jobs/",
        }

        mock_fetch_jobs = AsyncMock(return_value=mock_result)

        with patch("connectors.lever_client.lever_client.fetch_jobs", mock_fetch_jobs):
            with patch("core.job_fetching.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = mock_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_company_jobs(payload)

        assert scrape_url_used == "https://startup.io/jobs/"
        assert result["source"] == "company_site"


class TestSlugGeneration:
    """Test company slug generation for API discovery."""

    def test_basic_slug_generation(self):
        """Basic company names generate correct slugs."""
        from core.job_fetching.job_fetcher import _generate_company_slugs

        # Simple company name
        slugs = _generate_company_slugs("Ditto")
        assert "ditto" in slugs

        # Multi-word company
        slugs = _generate_company_slugs("Circle So")
        assert "circleso" in slugs
        assert "circle-so" in slugs
        assert "circle" in slugs

    def test_slug_from_domain(self):
        """Domain is used for slug generation."""
        from core.job_fetching.job_fetcher import _generate_company_slugs

        slugs = _generate_company_slugs("Bluefish", domain="bluefishai.com")
        assert "bluefish" in slugs
        assert "bluefishai" in slugs

    def test_camelcase_slug_generation(self):
        """CamelCase company names get split slugs."""
        from core.job_fetching.job_fetcher import _generate_company_slugs

        slugs = _generate_company_slugs("LilaSciences")
        assert "lilasciences" in slugs
        assert "lila-sciences" in slugs


class TestJobNormalization:
    """Test job normalization for different ATS formats."""

    def test_ashby_jobs_normalized(self):
        """Ashby jobs are normalized to standard format."""
        from core.job_fetching.job_fetcher import _normalize_ashby_jobs

        ashby_jobs = [
            {
                "title": "Software Engineer",
                "hostedUrl": "https://jobs.ashbyhq.com/ramp/123",
                "location": {"name": "New York"},
                "department": "Engineering",
                "employmentType": "Full-time",
            },
            {
                "title": "Designer",
                "id": "456",
                # No hostedUrl - should use fallback
                "location": "Remote",  # String instead of dict
            },
        ]

        normalized = _normalize_ashby_jobs(ashby_jobs, "ramp")

        assert len(normalized) == 2

        # First job
        assert normalized[0]["title"] == "Software Engineer"
        assert normalized[0]["application_url"] == "https://jobs.ashbyhq.com/ramp/123"
        assert normalized[0]["location"] == "New York"
        assert normalized[0]["department"] == "Engineering"
        assert normalized[0]["employment_type"] == "Full-time"

        # Second job - fallback URL
        assert normalized[1]["title"] == "Designer"
        assert "ramp/456" in normalized[1]["application_url"]

    def test_lever_jobs_normalized(self):
        """Lever jobs are normalized to standard format."""
        from core.job_fetching.job_fetcher import _normalize_lever_jobs

        lever_jobs = [
            {
                "title": "Product Manager",
                "absolute_url": "https://jobs.lever.co/company/abc",
                "location": "San Francisco",
                "department": "Product",
                "employment_type": "Full-time",
                "workplace_type": "Hybrid",
            },
        ]

        normalized = _normalize_lever_jobs(lever_jobs, "company")

        assert len(normalized) == 1
        assert normalized[0]["title"] == "Product Manager"
        assert normalized[0]["application_url"] == "https://jobs.lever.co/company/abc"
        assert normalized[0]["location"] == "San Francisco"
        assert normalized[0]["remote_status"] == "Hybrid"

    def test_greenhouse_jobs_normalized(self):
        """Greenhouse jobs are normalized to standard format."""
        from core.job_fetching.job_fetcher import _normalize_greenhouse_jobs

        # Greenhouse API returns jobs in this format
        greenhouse_jobs = [
            {
                "title": "Data Scientist",
                "absolute_url": "https://boards.greenhouse.io/company/jobs/789",
                "location": {"name": "Remote"},
            },
            {
                "title": "Analyst",
                "absolute_url": "https://boards.greenhouse.io/company/jobs/012",
                "location": {"name": "New York"},
            },
        ]

        normalized = _normalize_greenhouse_jobs(greenhouse_jobs, "company")

        assert len(normalized) == 2

        # First job
        assert normalized[0]["title"] == "Data Scientist"
        assert normalized[0]["application_url"] == "https://boards.greenhouse.io/company/jobs/789"
        assert normalized[0]["location"] == "Remote"
        assert normalized[0]["department"] is None  # Not in API response

        # Second job
        assert normalized[1]["title"] == "Analyst"
        assert normalized[1]["location"] == "New York"
