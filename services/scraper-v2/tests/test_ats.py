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
