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
        from core.jobs.job_fetcher import fetch_jobs

        payload = {
            "domain": "ramp.com",
            "company_name": "Ramp",
            "career_page_url": "https://jobs.ashbyhq.com/ramp",
        }

        # Mock registry to return jobs via API
        mock_jobs = [{"title": "Engineer", "application_url": "https://..."}]

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://jobs.ashbyhq.com/ramp", mock_jobs, None)
            )

            with patch("scrapers.infrastructure.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_jobs(payload)

        # Verify API was called
        mock_registry.fetch_from_known_ats.assert_called_once_with("ashby", "ramp")

        # Verify result
        assert result["source"] == "ashby_api"
        assert len(result["jobs"]) == 1

    @pytest.mark.asyncio
    async def test_lever_url_uses_api_not_browser(self):
        """Lever URL routes to API client, not browser."""
        from core.jobs.job_fetcher import fetch_jobs

        payload = {
            "domain": "prismic.io",
            "company_name": "Prismic",
            "career_page_url": "https://jobs.lever.co/prismic",
        }

        mock_jobs = [{"title": "Designer", "application_url": "https://..."}]

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://jobs.lever.co/prismic", mock_jobs, None)
            )

            with patch("scrapers.infrastructure.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_jobs(payload)

        mock_registry.fetch_from_known_ats.assert_called_once_with("lever", "prismic")
        assert result["source"] == "lever_api"

    @pytest.mark.asyncio
    async def test_greenhouse_url_uses_api_not_browser(self):
        """Greenhouse URL routes to API client, not browser."""
        from core.jobs.job_fetcher import fetch_jobs

        payload = {
            "domain": "olipop.com",
            "company_name": "Olipop",
            "career_page_url": "https://job-boards.greenhouse.io/olipop",
        }

        mock_jobs = [{"title": "Manager", "application_url": "https://..."}]

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://job-boards.greenhouse.io/olipop", mock_jobs, None)
            )

            with patch("scrapers.infrastructure.browser_pool.browser_pool.acquire", mock_browser_acquire):
                result = await fetch_jobs(payload)

        mock_registry.fetch_from_known_ats.assert_called_once_with("greenhouse", "olipop")
        assert result["source"] == "greenhouse_api"

    @pytest.mark.asyncio
    async def test_custom_url_uses_browser(self):
        """Custom career page URL uses Playwright browser."""
        from core.jobs.job_fetcher import fetch_jobs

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

        with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
            mock_pool.acquire = track_browser_acquire

            with patch(
                "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                new_callable=AsyncMock,
                return_value=mock_scrape_result,
            ):
                result = await fetch_jobs(payload)

        assert browser_acquired is True
        assert result["source"] == "playwright"

    @pytest.mark.asyncio
    async def test_no_career_url_api_discovery_success(self):
        """No career URL triggers API discovery - returns jobs if ATS found."""
        from core.jobs.job_fetcher import fetch_jobs

        payload = {
            "domain": "ditto.com",
            "company_name": "Ditto",
            # No career_page_url - triggers API discovery
        }

        # Mock registry discover_jobs to return found jobs
        mock_jobs = [
            {"title": "Engineer", "application_url": "https://jobs.ashbyhq.com/ditto/123"},
            {"title": "Designer", "application_url": "https://jobs.ashbyhq.com/ditto/456"},
        ]

        browser_acquired = False

        @asynccontextmanager
        async def track_browser_acquire():
            nonlocal browser_acquired
            browser_acquired = True
            yield MagicMock()

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            mock_registry.discover_jobs = AsyncMock(
                return_value=("ashby", "https://jobs.ashbyhq.com/ditto", mock_jobs)
            )

            with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire
                result = await fetch_jobs(payload)

        # API discovery found Ashby - no browser needed
        assert browser_acquired is False
        assert result["source"] == "ashby_api"
        assert len(result["jobs"]) == 2
        assert result["career_page_url"] == "https://jobs.ashbyhq.com/ditto"

    @pytest.mark.asyncio
    async def test_no_career_url_api_discovery_fails_uses_browser(self):
        """No career URL + API discovery fails -> falls back to browser."""
        from core.jobs.job_fetcher import fetch_jobs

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

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            # Discovery returns None - no ATS found
            mock_registry.discover_jobs = AsyncMock(return_value=None)

            with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    new_callable=AsyncMock,
                    return_value=mock_scrape_result,
                ):
                    result = await fetch_jobs(payload)

        assert browser_acquired is True
        assert result["source"] == "playwright"


class TestRedirectFallback:
    """Test fallback to browser scraping when ATS redirects."""

    @pytest.mark.asyncio
    async def test_greenhouse_redirect_falls_back_to_browser(self):
        """Greenhouse redirect triggers browser fallback."""
        from core.jobs.job_fetcher import fetch_jobs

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

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            # Greenhouse returns redirect
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://job-boards.greenhouse.io/figma", [], "https://www.figma.com/careers/")
            )

            with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = track_browser_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_jobs(payload)

        # Verify browser was used with redirect URL
        assert browser_acquired is True
        assert scrape_url_used == "https://www.figma.com/careers/"

        # Verify result
        assert result["source"] == "playwright"
        assert len(result["jobs"]) == 2
        assert result["career_page_url"] == "https://www.figma.com/careers/"

    @pytest.mark.asyncio
    async def test_ashby_redirect_falls_back_to_browser(self):
        """Ashby redirect triggers browser fallback."""
        from core.jobs.job_fetcher import fetch_jobs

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

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            # Ashby returns redirect
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://jobs.ashbyhq.com/company", [], "https://company.com/careers/")
            )

            with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = mock_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_jobs(payload)

        assert scrape_url_used == "https://company.com/careers/"
        assert result["source"] == "playwright"

    @pytest.mark.asyncio
    async def test_lever_redirect_falls_back_to_browser(self):
        """Lever redirect triggers browser fallback."""
        from core.jobs.job_fetcher import fetch_jobs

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

        with patch("core.jobs.job_fetcher.ats_registry") as mock_registry:
            # Lever returns redirect
            mock_registry.fetch_from_known_ats = AsyncMock(
                return_value=("https://jobs.lever.co/startup", [], "https://startup.io/jobs/")
            )

            with patch("core.jobs.job_fetcher.browser_pool") as mock_pool:
                mock_pool.acquire = mock_acquire

                with patch(
                    "scrapers.career_page.scraper.career_page_scraper.scrape_with_browser",
                    side_effect=mock_scrape_with_browser,
                ):
                    result = await fetch_jobs(payload)

        assert scrape_url_used == "https://startup.io/jobs/"
        assert result["source"] == "playwright"


class TestSlugGeneration:
    """Test company slug generation for API discovery."""

    def test_basic_slug_generation(self):
        """Basic company names generate correct slugs."""
        from core.jobs.job_fetcher import _generate_company_slugs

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
        from core.jobs.job_fetcher import _generate_company_slugs

        slugs = _generate_company_slugs("Bluefish", domain="bluefishai.com")
        assert "bluefish" in slugs
        assert "bluefishai" in slugs

    def test_camelcase_slug_generation(self):
        """CamelCase company names get split slugs."""
        from core.jobs.job_fetcher import _generate_company_slugs

        slugs = _generate_company_slugs("LilaSciences")
        assert "lilasciences" in slugs
        assert "lila-sciences" in slugs


class TestJobNormalization:
    """Test job normalization for different ATS formats."""

    def test_ashby_jobs_normalized(self):
        """Ashby jobs are normalized to standard format."""
        from core.jobs.ats_clients import AshbyATSClient

        client = AshbyATSClient()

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

        normalized = client.normalize_jobs(ashby_jobs, "ramp")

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
        from core.jobs.ats_clients import LeverATSClient

        client = LeverATSClient()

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

        normalized = client.normalize_jobs(lever_jobs, "company")

        assert len(normalized) == 1
        assert normalized[0]["title"] == "Product Manager"
        assert normalized[0]["application_url"] == "https://jobs.lever.co/company/abc"
        assert normalized[0]["location"] == "San Francisco"
        assert normalized[0]["remote_status"] == "Hybrid"

    def test_greenhouse_jobs_normalized(self):
        """Greenhouse jobs are normalized to standard format."""
        from core.jobs.ats_clients import GreenhouseATSClient

        client = GreenhouseATSClient()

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

        normalized = client.normalize_jobs(greenhouse_jobs, "company")

        assert len(normalized) == 2

        # First job
        assert normalized[0]["title"] == "Data Scientist"
        assert normalized[0]["application_url"] == "https://boards.greenhouse.io/company/jobs/789"
        assert normalized[0]["location"] == "Remote"
        assert normalized[0]["department"] is None  # Not in API response

        # Second job
        assert normalized[1]["title"] == "Analyst"
        assert normalized[1]["location"] == "New York"
