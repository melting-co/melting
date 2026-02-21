"""Tests for jobs/discover.py — 4-path routing."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ats.base import AtsMatch
from exceptions import ScraperException
from jobs.models import DiscoveryResult, ExtractedJob


def _make_ats_module(jobs_response, normalize_result):
    """Create a mock ATS module with client and normalize."""
    module = MagicMock()
    module.client.fetch_jobs = AsyncMock(return_value=jobs_response)
    module.normalize = MagicMock(return_value=normalize_result)
    return module


def _mock_browser_pool():
    """Create a mock browser_pool context manager."""
    browser = AsyncMock()
    page = AsyncMock()
    browser.new_page = AsyncMock(return_value=page)
    browser.navigate_with_rate_limit = AsyncMock()

    pool_cm = AsyncMock()
    pool_cm.__aenter__ = AsyncMock(return_value=browser)
    pool_cm.__aexit__ = AsyncMock(return_value=False)

    return pool_cm, browser, page


class TestPath1KnownAtsUrl:
    """Path 1: career_page_url provided + detected as ATS → HTTP client fetch."""

    @pytest.mark.asyncio
    async def test_greenhouse_url_fetches_via_api(self):
        ats_match = AtsMatch(ats_type="greenhouse", slug="stripe", url="https://job-boards.greenhouse.io/stripe")
        module = _make_ats_module(
            jobs_response={"total_jobs": 2, "jobs": [{"title": "SWE", "absolute_url": "https://greenhouse.io/stripe/1", "location": None}]},
            normalize_result=[{"title": "SWE", "application_url": "https://greenhouse.io/stripe/1", "location": None}],
        )

        with patch("jobs.discover.registry") as mock_registry:
            mock_registry.detect.return_value = ats_match
            mock_registry.get_by_type.return_value = module

            from jobs.discover import discover_jobs
            result = await discover_jobs("stripe.com", "Stripe", "https://job-boards.greenhouse.io/stripe")

        assert isinstance(result, DiscoveryResult)
        assert result.source == "greenhouse"
        assert len(result.jobs) == 1
        assert result.jobs[0].title == "SWE"
        assert result.career_page_url == "https://job-boards.greenhouse.io/stripe"

    @pytest.mark.asyncio
    async def test_ats_redirect_falls_back_to_browser(self):
        """When ATS redirects, should fall through to browser-based discovery."""
        ats_match = AtsMatch(ats_type="greenhouse", slug="oldco", url="https://job-boards.greenhouse.io/oldco")
        module = _make_ats_module(
            jobs_response={"total_jobs": 0, "jobs": [], "redirected_to": "https://oldco.com/careers"},
            normalize_result=[],
        )

        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser_discover:
            mock_registry.detect.return_value = ats_match
            mock_registry.get_by_type.return_value = module
            mock_pool.acquire.return_value = pool_cm
            mock_browser_discover.return_value = DiscoveryResult(
                career_page_url="https://oldco.com/careers",
                jobs=[],
                source="company_site",
            )

            from jobs.discover import discover_jobs
            result = await discover_jobs("oldco.com", "OldCo", "https://job-boards.greenhouse.io/oldco")

        assert result.source == "company_site"
        mock_browser_discover.assert_called_once()


class TestPath2KnownNonAtsUrl:
    """Path 2: career_page_url provided + NOT an ATS → browser scraping."""

    @pytest.mark.asyncio
    async def test_custom_url_goes_to_browser(self):
        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser_discover:
            mock_registry.detect.return_value = None
            mock_pool.acquire.return_value = pool_cm
            mock_browser_discover.return_value = DiscoveryResult(
                career_page_url="https://stripe.com/jobs",
                jobs=[ExtractedJob(title="SWE", application_url="https://stripe.com/jobs/1")],
                raw_content_length=5000,
                source="company_site",
            )

            from jobs.discover import discover_jobs
            result = await discover_jobs("stripe.com", "Stripe", "https://stripe.com/jobs")

        assert result.source == "company_site"
        assert len(result.jobs) == 1
        mock_browser_discover.assert_called_once()
        call_args = mock_browser_discover.call_args
        assert call_args[0][4] == "https://stripe.com/jobs"


class TestPath3NoUrlAtsDetected:
    """Path 3: No URL + ATS detected during browser exploration."""

    @pytest.mark.asyncio
    async def test_career_url_is_ats(self):
        """Career page URL itself is an ATS URL (e.g., careers.stripe.com redirects to Greenhouse)."""
        ats_match = AtsMatch(ats_type="ashby", slug="testco", url="https://jobs.ashbyhq.com/testco")
        module = _make_ats_module(
            jobs_response={"total_jobs": 3, "jobs": [{"title": "PM", "hostedUrl": "https://jobs.ashbyhq.com/testco/1", "location": None, "department": None, "employmentType": None}]},
            normalize_result=[{"title": "PM", "application_url": "https://jobs.ashbyhq.com/testco/1"}],
        )

        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find, \
             patch("jobs.discover.registry") as mock_registry:
            mock_find.return_value = "https://jobs.ashbyhq.com/testco"
            mock_registry.detect.return_value = ats_match
            mock_registry.get_by_type.return_value = module

            result = await _discover_with_browser(page, browser, "testco.com", "TestCo", None)

        assert result.source == "ashby"
        assert len(result.jobs) == 1
        browser.navigate_with_rate_limit.assert_not_called()

    @pytest.mark.asyncio
    async def test_ats_detected_on_page_iframe(self):
        """ATS detected via iframe on the career page."""
        ats_match = AtsMatch(ats_type="lever", slug="acme", url="https://jobs.lever.co/acme")
        module = _make_ats_module(
            jobs_response={"total_jobs": 5, "jobs": [{"title": "Eng", "absolute_url": "https://jobs.lever.co/acme/1", "location": "Remote"}]},
            normalize_result=[{"title": "Eng", "application_url": "https://jobs.lever.co/acme/1", "location": "Remote"}],
        )

        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find, \
             patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._find_job_listings_link", new_callable=AsyncMock):
            mock_find.return_value = "https://acme.com/careers"
            mock_registry.detect.return_value = None
            mock_registry.detect_on_page = AsyncMock(return_value=ats_match)
            mock_registry.get_by_type.return_value = module

            result = await _discover_with_browser(page, browser, "acme.com", "Acme", None)

        assert result.source == "lever"
        assert len(result.jobs) == 1
        browser.navigate_with_rate_limit.assert_called_once()

    @pytest.mark.asyncio
    async def test_ats_detected_from_job_listings_link(self):
        """Job listings link points to an ATS URL."""
        ats_match = AtsMatch(ats_type="greenhouse", slug="demo", url="https://job-boards.greenhouse.io/demo")
        module = _make_ats_module(
            jobs_response={"total_jobs": 2, "jobs": [{"title": "Dev", "absolute_url": "https://greenhouse.io/demo/1", "location": None}]},
            normalize_result=[{"title": "Dev", "application_url": "https://greenhouse.io/demo/1"}],
        )

        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find, \
             patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._find_job_listings_link", new_callable=AsyncMock) as mock_listings:
            mock_find.return_value = "https://demo.com/careers"
            mock_registry.detect.side_effect = [None, ats_match]
            mock_registry.detect_on_page = AsyncMock(return_value=None)
            mock_registry.get_by_type.return_value = module
            mock_listings.return_value = "https://job-boards.greenhouse.io/demo"

            result = await _discover_with_browser(page, browser, "demo.com", "Demo", None)

        assert result.source == "greenhouse"


class TestPath4NoAtsLlmExtraction:
    """Path 4: No URL + no ATS → browser + LLM extraction."""

    @pytest.mark.asyncio
    async def test_falls_through_to_llm(self):
        extracted_jobs = [
            ExtractedJob(title="Backend Engineer", application_url="https://example.com/jobs/1"),
            ExtractedJob(title="Frontend Engineer", application_url="https://example.com/jobs/2"),
        ]

        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find, \
             patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._find_job_listings_link", new_callable=AsyncMock) as mock_listings, \
             patch("jobs.discover.paginate_and_collect_pages", new_callable=AsyncMock) as mock_paginate, \
             patch("jobs.discover._extract_jobs_in_batches", new_callable=AsyncMock) as mock_extract:
            mock_find.return_value = "https://example.com/careers"
            mock_registry.detect.return_value = None
            mock_registry.detect_on_page = AsyncMock(return_value=None)
            mock_listings.return_value = None
            mock_paginate.return_value = [{"text": "job listings here", "links": []}]
            mock_extract.return_value = extracted_jobs

            result = await _discover_with_browser(page, browser, "example.com", "Example", None)

        assert result.source == "company_site"
        assert len(result.jobs) == 2
        assert result.raw_content_length == len("job listings here")
        mock_extract.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_career_page_found_returns_empty(self):
        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find:
            mock_find.side_effect = ValueError("No careers page found for nopage.com")

            result = await _discover_with_browser(page, browser, "nopage.com", "NoPage", None)

        assert result.jobs == []
        assert result.career_page_url is None
        assert result.source == "company_site"


class TestFetchFromAts:
    @pytest.mark.asyncio
    async def test_normalizes_jobs_to_extracted_job(self):
        ats_match = AtsMatch(ats_type="ashby", slug="co", url="https://jobs.ashbyhq.com/co")
        module = _make_ats_module(
            jobs_response={"total_jobs": 1, "jobs": [{"title": "Eng", "hostedUrl": "https://jobs.ashbyhq.com/co/1"}]},
            normalize_result=[{
                "title": "Eng",
                "application_url": "https://jobs.ashbyhq.com/co/1",
                "location": "SF",
                "department": "Engineering",
                "employment_type": "Full-time",
                "remote_status": "Remote",
                "extra_field": "ignored",
            }],
        )

        with patch("jobs.discover.registry") as mock_registry:
            mock_registry.get_by_type.return_value = module

            from jobs.discover import _fetch_from_ats
            result = await _fetch_from_ats(ats_match, "https://jobs.ashbyhq.com/co")

        assert result is not None
        assert len(result.jobs) == 1
        job = result.jobs[0]
        assert isinstance(job, ExtractedJob)
        assert job.title == "Eng"
        assert job.location == "SF"
        assert job.department == "Engineering"

    @pytest.mark.asyncio
    async def test_redirect_returns_none(self):
        ats_match = AtsMatch(ats_type="greenhouse", slug="gone", url="https://job-boards.greenhouse.io/gone")
        module = _make_ats_module(
            jobs_response={"redirected_to": "https://gone.com/careers", "total_jobs": 0, "jobs": []},
            normalize_result=[],
        )

        with patch("jobs.discover.registry") as mock_registry:
            mock_registry.get_by_type.return_value = module

            from jobs.discover import _fetch_from_ats
            result = await _fetch_from_ats(ats_match, "https://job-boards.greenhouse.io/gone")

        assert result is None


class TestDiscoverWithBrowserUrlProvided:
    """Path 2: career_page_url provided (non-ATS) → browser flow."""

    @pytest.mark.asyncio
    async def test_skips_career_page_finding_when_url_provided(self):
        extracted_jobs = [ExtractedJob(title="SWE", application_url="https://co.com/jobs/1")]

        from jobs.discover import _discover_with_browser

        page = AsyncMock()
        browser = AsyncMock()

        with patch("jobs.discover._find_career_page", new_callable=AsyncMock) as mock_find, \
             patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._find_job_listings_link", new_callable=AsyncMock) as mock_listings, \
             patch("jobs.discover.paginate_and_collect_pages", new_callable=AsyncMock) as mock_paginate, \
             patch("jobs.discover._extract_jobs_in_batches", new_callable=AsyncMock) as mock_extract:
            mock_registry.detect.return_value = None
            mock_registry.detect_on_page = AsyncMock(return_value=None)
            mock_listings.return_value = None
            mock_paginate.return_value = [{"text": "jobs", "links": []}]
            mock_extract.return_value = extracted_jobs

            result = await _discover_with_browser(
                page, browser, "co.com", "Co", "https://co.com/careers"
            )

        mock_find.assert_not_called()
        assert result.career_page_url == "https://co.com/careers"
        assert len(result.jobs) == 1


class TestAtsFallbackOnBotProtection:
    """ATS brute-force fallback when bot protection blocks the browser."""

    @pytest.mark.asyncio
    async def test_fallback_finds_jobs_via_greenhouse(self):
        """Bot protection → greenhouse fallback returns jobs."""
        ats_match = AtsMatch(
            ats_type="greenhouse", slug="anthropic",
            url="https://job-boards.greenhouse.io/anthropic",
        )
        module = _make_ats_module(
            jobs_response={"total_jobs": 1, "jobs": [{"title": "SWE", "absolute_url": "https://greenhouse.io/anthropic/1", "location": None}]},
            normalize_result=[{"title": "SWE", "application_url": "https://greenhouse.io/anthropic/1"}],
        )

        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser:
            mock_registry.detect.side_effect = [
                None,  # career_page_url check in discover_jobs
                ats_match,  # greenhouse fallback URL
            ]
            mock_registry.get_by_type.return_value = module
            mock_pool.acquire.return_value = pool_cm
            mock_browser.side_effect = ScraperException("Bot protection did not resolve")

            from jobs.discover import discover_jobs
            result = await discover_jobs("anthropic.com", "Anthropic", "https://anthropic.com/careers")

        assert result.source == "greenhouse"
        assert len(result.jobs) == 1
        assert result.jobs[0].title == "SWE"

    @pytest.mark.asyncio
    async def test_fallback_tries_multiple_ats(self):
        """Greenhouse empty → ashby returns jobs."""
        greenhouse_match = AtsMatch(
            ats_type="greenhouse", slug="acme",
            url="https://job-boards.greenhouse.io/acme",
        )
        ashby_match = AtsMatch(
            ats_type="ashby", slug="acme",
            url="https://jobs.ashbyhq.com/acme",
        )
        greenhouse_module = _make_ats_module(
            jobs_response={"total_jobs": 0, "jobs": []},
            normalize_result=[],
        )
        ashby_module = _make_ats_module(
            jobs_response={"total_jobs": 1, "jobs": [{"title": "PM", "hostedUrl": "https://jobs.ashbyhq.com/acme/1"}]},
            normalize_result=[{"title": "PM", "application_url": "https://jobs.ashbyhq.com/acme/1"}],
        )

        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser:
            mock_registry.detect.side_effect = [
                None,  # career_page_url check
                greenhouse_match,  # greenhouse fallback
                ashby_match,  # ashby fallback
            ]
            mock_registry.get_by_type.side_effect = [greenhouse_module, ashby_module]
            mock_pool.acquire.return_value = pool_cm
            mock_browser.side_effect = ScraperException("Bot protection did not resolve")

            from jobs.discover import discover_jobs
            result = await discover_jobs("acme.com", "Acme", "https://acme.com/careers")

        assert result.source == "ashby"
        assert len(result.jobs) == 1

    @pytest.mark.asyncio
    async def test_fallback_all_fail_reraises(self):
        """All ATS attempts fail → original ScraperException re-raised."""
        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser:
            # All detect calls return matches but with 0 jobs
            empty_module = _make_ats_module(
                jobs_response={"total_jobs": 0, "jobs": []},
                normalize_result=[],
            )
            mock_registry.detect.side_effect = [
                None,  # career_page_url check
                AtsMatch(ats_type="greenhouse", slug="nojobs", url="https://job-boards.greenhouse.io/nojobs"),
                AtsMatch(ats_type="ashby", slug="nojobs", url="https://jobs.ashbyhq.com/nojobs"),
                AtsMatch(ats_type="lever", slug="nojobs", url="https://jobs.lever.co/nojobs"),
            ]
            mock_registry.get_by_type.return_value = empty_module
            mock_pool.acquire.return_value = pool_cm
            mock_browser.side_effect = ScraperException("Bot protection did not resolve")

            from jobs.discover import discover_jobs
            with pytest.raises(ScraperException, match="Bot protection"):
                await discover_jobs("nojobs.com", "NoJobs", "https://nojobs.com/careers")

    @pytest.mark.asyncio
    async def test_fallback_not_triggered_on_success(self):
        """Normal browser flow succeeds → no ATS fallback attempted."""
        pool_cm, browser, page = _mock_browser_pool()

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover.browser_pool") as mock_pool, \
             patch("jobs.discover._discover_with_browser", new_callable=AsyncMock) as mock_browser, \
             patch("jobs.discover._try_ats_fallback", new_callable=AsyncMock) as mock_fallback:
            mock_registry.detect.return_value = None
            mock_pool.acquire.return_value = pool_cm
            mock_browser.return_value = DiscoveryResult(
                career_page_url="https://co.com/careers",
                jobs=[ExtractedJob(title="SWE", application_url="https://co.com/1")],
                source="company_site",
            )

            from jobs.discover import discover_jobs
            result = await discover_jobs("co.com", "Co", "https://co.com/careers")

        assert result.source == "company_site"
        mock_fallback.assert_not_called()


class TestSlugExtraction:
    """Test domain → slug extraction for ATS fallback."""

    @pytest.mark.asyncio
    async def test_simple_domain(self):
        from jobs.discover import _try_ats_fallback

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._fetch_from_ats", new_callable=AsyncMock) as mock_fetch:
            mock_registry.detect.return_value = AtsMatch(
                ats_type="greenhouse", slug="anthropic",
                url="https://job-boards.greenhouse.io/anthropic",
            )
            mock_fetch.return_value = DiscoveryResult(
                career_page_url="https://job-boards.greenhouse.io/anthropic",
                jobs=[ExtractedJob(title="SWE", application_url="https://greenhouse.io/anthropic/1")],
                source="greenhouse",
            )

            result = await _try_ats_fallback("anthropic.com", "Anthropic")

        # Verify the URL used the correct slug
        mock_registry.detect.assert_called_with("https://job-boards.greenhouse.io/anthropic")

    @pytest.mark.asyncio
    async def test_hyphenated_domain(self):
        from jobs.discover import _try_ats_fallback

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._fetch_from_ats", new_callable=AsyncMock) as mock_fetch:
            mock_registry.detect.return_value = None
            mock_fetch.return_value = None

            await _try_ats_fallback("my-company.io", "My Company")

        # First call should use "my-company" as slug
        first_call = mock_registry.detect.call_args_list[0]
        assert first_call[0][0] == "https://job-boards.greenhouse.io/my-company"

    @pytest.mark.asyncio
    async def test_subdomain_uses_first_part(self):
        from jobs.discover import _try_ats_fallback

        with patch("jobs.discover.registry") as mock_registry, \
             patch("jobs.discover._fetch_from_ats", new_callable=AsyncMock) as mock_fetch:
            mock_registry.detect.return_value = None
            mock_fetch.return_value = None

            await _try_ats_fallback("sub.domain.com", "Sub Domain")

        first_call = mock_registry.detect.call_args_list[0]
        assert first_call[0][0] == "https://job-boards.greenhouse.io/sub"
