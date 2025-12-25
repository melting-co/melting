"""
Unit tests for ATS clients (Ashby, Lever, Greenhouse)

Tests:
- Successful job fetching from REST APIs
- 404 handling (company doesn't use that ATS)
- Rate limiting
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest


class MockResponse:
    """Mock httpx response for testing REST API calls."""

    def __init__(
        self,
        status_code: int = 200,
        json_data: dict | list = None,
        headers: dict = None,
    ):
        self.status_code = status_code
        self._json_data = json_data
        self.headers = headers or {}

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=MagicMock(),
                response=self,
            )


class TestAshbyClient:
    """Test Ashby REST API client."""

    @pytest.mark.asyncio
    async def test_fetches_jobs_from_api(self):
        """Ashby client fetches jobs from REST API."""
        from connectors.ashby_client import AshbyClient

        client = AshbyClient()

        # Mock API response
        api_response = {
            "jobs": [
                {"title": "Engineer", "isListed": True, "hostedUrl": "https://jobs.ashbyhq.com/ditto/123"},
                {"title": "Designer", "isListed": True, "hostedUrl": "https://jobs.ashbyhq.com/ditto/456"},
                {"title": "Hidden Job", "isListed": False},  # Should be filtered out
            ]
        }
        mock_response = MockResponse(status_code=200, json_data=api_response)

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_jobs("https://jobs.ashbyhq.com/ditto")

        # Only listed jobs returned
        assert result["total_jobs"] == 2
        assert len(result["jobs"]) == 2
        assert result["company_slug"] == "ditto"

    @pytest.mark.asyncio
    async def test_404_returns_empty(self):
        """Ashby 404 returns empty result, not error."""
        from connectors.ashby_client import AshbyClient

        client = AshbyClient()

        mock_response = MockResponse(status_code=404)
        mock_response.raise_for_status = MagicMock(
            side_effect=httpx.HTTPStatusError("404", request=MagicMock(), response=mock_response)
        )

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_jobs("https://jobs.ashbyhq.com/nonexistent")

        assert result["total_jobs"] == 0
        assert result["jobs"] == []


class TestLeverClient:
    """Test Lever REST API client."""

    @pytest.mark.asyncio
    async def test_fetches_jobs_from_api(self):
        """Lever client fetches jobs from REST API."""
        from connectors.lever_client import LeverClient

        client = LeverClient()

        # Lever API returns array of jobs directly
        api_response = [
            {
                "id": "abc123",
                "text": "Software Engineer",
                "categories": {
                    "location": "San Francisco",
                    "department": "Engineering",
                    "commitment": "Full-time",
                },
                "hostedUrl": "https://jobs.lever.co/duffel/abc123",
            },
            {
                "id": "def456",
                "text": "Product Designer",
                "categories": {
                    "location": "Remote",
                    "department": "Design",
                },
                "hostedUrl": "https://jobs.lever.co/duffel/def456",
            },
        ]
        mock_response = MockResponse(status_code=200, json_data=api_response)

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_jobs("https://jobs.lever.co/duffel")

        assert result["total_jobs"] == 2
        assert len(result["jobs"]) == 2
        assert result["jobs"][0]["title"] == "Software Engineer"
        assert result["jobs"][0]["location"] == "San Francisco"

    @pytest.mark.asyncio
    async def test_404_returns_empty(self):
        """Lever 404 returns empty result, not error."""
        from connectors.lever_client import LeverClient

        client = LeverClient()

        mock_response = MockResponse(status_code=404)
        mock_response.raise_for_status = MagicMock(
            side_effect=httpx.HTTPStatusError("404", request=MagicMock(), response=mock_response)
        )

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_jobs("https://jobs.lever.co/nonexistent")

        assert result["total_jobs"] == 0
        assert result["jobs"] == []


class TestGreenhouseClient:
    """Test Greenhouse REST API client."""

    @pytest.mark.asyncio
    async def test_fetches_jobs_from_api(self):
        """Greenhouse client fetches jobs from REST API."""
        from connectors.greenhouse_client import GreenhouseClient

        client = GreenhouseClient()

        # Greenhouse API returns {"jobs": [...]}
        api_response = {
            "jobs": [
                {
                    "id": 123,
                    "title": "Data Scientist",
                    "absolute_url": "https://job-boards.greenhouse.io/circleso/jobs/123",
                    "location": {"name": "Remote"},
                },
                {
                    "id": 456,
                    "title": "Backend Engineer",
                    "absolute_url": "https://job-boards.greenhouse.io/circleso/jobs/456",
                    "location": {"name": "New York"},
                },
            ]
        }
        mock_response = MockResponse(status_code=200, json_data=api_response)

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_all_jobs("https://job-boards.greenhouse.io/circleso")

        assert result["total_jobs"] == 2
        assert len(result["jobs"]) == 2

    @pytest.mark.asyncio
    async def test_404_returns_empty(self):
        """Greenhouse 404 returns empty result, not error."""
        from connectors.greenhouse_client import GreenhouseClient

        client = GreenhouseClient()

        mock_response = MockResponse(status_code=404)
        mock_response.raise_for_status = MagicMock(
            side_effect=httpx.HTTPStatusError("404", request=MagicMock(), response=mock_response)
        )

        with patch.object(client, "_get_client") as mock_get_client:
            mock_http_client = AsyncMock()
            mock_http_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_http_client

            result = await client.fetch_all_jobs("https://job-boards.greenhouse.io/nonexistent")

        assert result["total_jobs"] == 0
        assert result["jobs"] == []
