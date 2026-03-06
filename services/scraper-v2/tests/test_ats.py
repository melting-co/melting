"""ATS detection and client tests."""

import pytest

from src.ats import registry
from src.ats.base import is_valid_slug


class TestAtsDetection:
    """Tests for ATS URL detection."""

    def test_greenhouse_url_is_detected(self):
        """Greenhouse URL is detected and returns correct ATS type."""
        url = "https://boards.greenhouse.io/testcompany"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "greenhouse"
        assert match.slug == "testcompany"

    def test_lever_url_is_detected(self):
        """Lever URL is detected and returns correct ATS type."""
        url = "https://jobs.lever.co/testcompany"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "lever"
        assert match.slug == "testcompany"

    def test_ashby_url_is_detected(self):
        """Ashby URL is detected and returns correct ATS type."""
        url = "https://jobs.ashbyhq.com/testcompany"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "ashby"
        assert match.slug == "testcompany"

    def test_invalid_slug_is_rejected(self):
        """Invalid ATS slug (e.g., 'login') is rejected as invalid."""
        assert is_valid_slug("login") is False
        assert is_valid_slug("signin") is False
        assert is_valid_slug("auth") is False
        assert is_valid_slug("admin") is False

        url = "https://jobs.lever.co/login"
        match = registry.detect(url)
        assert match is None

    def test_wttj_url_is_detected(self):
        """WTTJ company URL is detected and returns correct ATS type."""
        url = "https://www.welcometothejungle.com/en/companies/ubisoft"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "wttj"
        assert match.slug == "ubisoft"

    def test_wttj_url_with_jobs_path_is_detected(self):
        """WTTJ URL with /jobs suffix is detected."""
        url = "https://www.welcometothejungle.com/fr/companies/ubisoft/jobs"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "wttj"
        assert match.slug == "ubisoft"

    def test_wttj_url_without_companies_returns_none(self):
        """WTTJ URL without /companies/ path returns None."""
        url = "https://www.welcometothejungle.com/en/jobs"

        match = registry.detect(url)

        assert match is None

    def test_workday_url_is_detected(self):
        """Workday URL is detected and returns correct ATS type."""
        url = "https://symbotic.wd504.myworkdayjobs.com/Symbotic"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "workday"
        assert match.slug == "symbotic"

    def test_workday_url_with_locale_is_detected(self):
        """Workday URL with locale prefix is detected."""
        url = "https://symbotic.wd504.myworkdayjobs.com/en-US/Symbotic"

        match = registry.detect(url)

        assert match is not None
        assert match.ats_type == "workday"
        assert match.slug == "symbotic"
        assert "symbotic.wd504.myworkdayjobs.com/Symbotic" in match.url

    def test_workday_non_workday_url_returns_none(self):
        """Non-Workday URL returns None."""
        url = "https://example.com/myworkdayjobs"

        match = registry.detect(url)

        assert match is None

    def test_non_ats_url_returns_none(self):
        """Non-ATS URL returns None (no match)."""
        url = "https://example.com/careers"

        match = registry.detect(url)

        assert match is None


class TestAtsClient:
    """Tests for ATS HTTP clients."""

    @pytest.mark.asyncio
    async def test_greenhouse_client_fetches_jobs(self):
        """Greenhouse URL is detected and jobs are fetched via HTTP API (no browser)."""
        from src.ats import greenhouse

        url = "https://boards.greenhouse.io/gusto"

        result = await greenhouse.client.fetch_jobs(url)

        assert "jobs" in result
        assert "total_jobs" in result
        assert isinstance(result["jobs"], list)

    @pytest.mark.asyncio
    async def test_lever_client_fetches_jobs(self):
        """Lever URL is detected and jobs are fetched via HTTP API."""
        from src.ats import lever

        url = "https://jobs.lever.co/openai"

        result = await lever.client.fetch_jobs(url)

        assert "jobs" in result
        assert "total_jobs" in result
        assert isinstance(result["jobs"], list)

    @pytest.mark.asyncio
    async def test_ashby_client_fetches_jobs(self):
        """Ashby URL is detected and jobs are fetched via HTTP API."""
        from src.ats import ashby

        url = "https://jobs.ashbyhq.com/ramp"

        result = await ashby.client.fetch_jobs(url)

        assert "jobs" in result
        assert "total_jobs" in result
        assert isinstance(result["jobs"], list)

    @pytest.mark.asyncio
    async def test_wttj_client_fetches_jobs(self):
        """WTTJ URL is detected and jobs are fetched via Algolia API."""
        from src.ats import wttj

        url = "https://www.welcometothejungle.com/en/companies/thefork"

        result = await wttj.client.fetch_jobs(url)

        assert "jobs" in result
        assert "total_jobs" in result
        assert isinstance(result["jobs"], list)
        assert result["total_jobs"] > 0

        # Verify job structure from Algolia transform
        job = result["jobs"][0]
        assert "name" in job
        assert "slug" in job
        assert "office" in job
        assert "department" in job

    @pytest.mark.asyncio
    async def test_wttj_normalize_maps_fields(self):
        """WTTJ normalize converts raw jobs to standard format."""
        from src.ats import wttj

        raw_jobs = [
            {
                "name": "Software Engineer",
                "slug": "software-engineer_paris",
                "description": "Great job building things",
                "contract_type": "full_time",
                "department": {"name": "Engineering"},
                "office": {"city": "Paris", "country": {"en": "France"}},
                "remote": "punctual",
                "salary_minimum": 50000,
                "salary_maximum": 70000,
                "salary_currency": "EUR",
                "salary_period": "yearly",
            }
        ]

        result = wttj.normalize(raw_jobs, "testcompany")

        assert len(result) == 1
        assert result[0]["title"] == "Software Engineer"
        assert result[0]["location"] == "Paris, France"
        assert result[0]["department"] == "Engineering"
        assert result[0]["employment_type"] == "full_time"
        assert result[0]["remote_status"] == "punctual"
        assert "testcompany" in result[0]["application_url"]

        # scraper_metadata captures salary + remote
        metadata = result[0]["scraper_metadata"]
        assert metadata["remote"] == "punctual"
        assert metadata["salary_minimum"] == 50000
        assert metadata["salary_maximum"] == 70000
        assert metadata["salary_currency"] == "EUR"

    @pytest.mark.asyncio
    async def test_wttj_normalize_no_metadata_when_empty(self):
        """WTTJ normalize returns None scraper_metadata when no extra fields."""
        from src.ats import wttj

        raw_jobs = [
            {
                "name": "Designer",
                "slug": "designer_london",
                "contract_type": "internship",
            }
        ]

        result = wttj.normalize(raw_jobs, "testcompany")

        assert result[0]["scraper_metadata"] is None
        assert result[0]["remote_status"] is None
        assert result[0]["location"] is None

    @pytest.mark.asyncio
    async def test_workday_client_fetches_jobs(self):
        """Workday URL is detected and jobs are fetched via CXS API."""
        from src.ats import workday

        url = "https://symbotic.wd504.myworkdayjobs.com/Symbotic"

        result = await workday.client.fetch_jobs(url)

        assert "jobs" in result
        assert "total_jobs" in result
        assert isinstance(result["jobs"], list)
        assert result["total_jobs"] > 0

        # Verify job structure from CXS API
        job = result["jobs"][0]
        assert "title" in job
        assert "externalPath" in job
        assert "_base_url" in job
        assert "_site_id" in job

    @pytest.mark.asyncio
    async def test_workday_normalize_maps_fields(self):
        """Workday normalize converts raw jobs to standard format."""
        from src.ats import workday

        raw_jobs = [
            {
                "title": "Software Engineer",
                "externalPath": "/job/Boston-MA/Software-Engineer_R1234",
                "timeType": "Full time",
                "locationsText": "Boston, MA",
                "postedOn": "Posted Today",
                "bulletFields": ["R1234"],
                "_base_url": "https://symbotic.wd504.myworkdayjobs.com",
                "_site_id": "Symbotic",
            }
        ]

        result = workday.normalize(raw_jobs, "symbotic")

        assert len(result) == 1
        assert result[0]["title"] == "Software Engineer"
        assert result[0]["location"] == "Boston, MA"
        assert result[0]["employment_type"] == "Full time"
        assert "symbotic.wd504.myworkdayjobs.com" in result[0]["application_url"]
        assert "/job/Boston-MA/Software-Engineer_R1234" in result[0]["application_url"]

        # scraper_metadata captures postedOn and bulletFields
        metadata = result[0]["scraper_metadata"]
        assert metadata["postedOn"] == "Posted Today"
        assert metadata["bulletFields"] == ["R1234"]

    @pytest.mark.asyncio
    async def test_workday_normalize_no_metadata_when_empty(self):
        """Workday normalize returns None scraper_metadata when no extra fields."""
        from src.ats import workday

        raw_jobs = [
            {
                "title": "Intern",
                "externalPath": "/job/Remote/Intern_R5678",
                "_base_url": "https://symbotic.wd504.myworkdayjobs.com",
                "_site_id": "Symbotic",
            }
        ]

        result = workday.normalize(raw_jobs, "symbotic")

        assert result[0]["scraper_metadata"] is None
        assert result[0]["location"] is None
        assert result[0]["employment_type"] is None

    @pytest.mark.asyncio
    async def test_ats_client_returns_empty_for_no_jobs(self):
        """ATS client returns empty list for company with no jobs."""
        from unittest.mock import AsyncMock, patch

        import httpx

        from src.ats import greenhouse

        url = "https://boards.greenhouse.io/nonexistentcompany"

        mock_response = AsyncMock()
        mock_response.status_code = 404
        mock_error = httpx.HTTPStatusError(
            "Not Found",
            request=AsyncMock(),
            response=mock_response,
        )

        with patch.object(greenhouse.client, "_get_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=mock_error)
            mock_get_client.return_value = mock_client

            result = await greenhouse.client.fetch_jobs(url)

        assert result["jobs"] == []
        assert result["total_jobs"] == 0
