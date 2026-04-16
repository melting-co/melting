"""
Integration tests for ScraperClient using fake API server.

These tests verify the HTTP layer works correctly:
- Request serialization
- Response parsing
- Error handling
- Authentication
"""
import pytest
from melting.connectors.scraper_client import ScraperClient
from melting.core.exceptions import ResourceNotFoundException, SystemOperationException


class TestScraperClientCareer:
    """Tests for career scrape queueing."""

    async def test_queue_career_scrape_success(self):
        """Verify successful career scrape queueing."""
        client = ScraperClient()

        result = await client.queue_career_scrape(
            company_id="test-company-123",
            company_name="Acme Corp",
            career_page_url="https://acme.com/careers",
        )

        assert result["status"] == "queued"
        assert "job_id" in result
        assert result["is_duplicate"] is False

    async def test_queue_career_scrape_duplicate(self):
        """Verify duplicate detection."""
        client = ScraperClient()

        result = await client.queue_career_scrape(
            company_id="test-company-123",
            company_name="Duplicate Corp",
            career_page_url="https://__duplicate__.com/careers",
        )

        assert result["is_duplicate"] is True

    async def test_queue_career_scrape_rate_limited(self):
        """Verify 429 handling."""
        client = ScraperClient()

        with pytest.raises(SystemOperationException) as exc_info:
            await client.queue_career_scrape(
                company_id="test-company-123",
                company_name="Rate Limited Corp",
                career_page_url="https://__rate_limit__.com/careers",
            )

        assert "error" in str(exc_info.value).lower()


class TestScraperClientJobDetail:
    """Tests for job detail scrape queueing."""

    async def test_queue_job_detail_scrape_success(self):
        """Verify successful job detail scrape queueing."""
        client = ScraperClient()

        result = await client.queue_job_detail_scrape(
            job_id="test-job-123",
            application_url="https://acme.com/jobs/engineer",
        )

        assert result["status"] == "queued"
        assert "queue_job_id" in result
        assert result["job_id"] == "test-job-123"
        assert result["is_duplicate"] is False

    async def test_queue_job_detail_scrape_server_error(self):
        """Verify 500 handling."""
        client = ScraperClient()

        with pytest.raises(SystemOperationException) as exc_info:
            await client.queue_job_detail_scrape(
                job_id="test-job-123",
                application_url="https://__error__.com/jobs/engineer",
            )

        assert "error" in str(exc_info.value).lower()


class TestScraperClientAuth:
    """Tests for authentication handling."""

    async def test_auth_failure_no_token(self):
        """Verify auth error when token not configured."""
        import os

        # Temporarily clear the auth token
        original_token = os.environ.get("SCRAPER_AUTH_TOKEN")
        os.environ["SCRAPER_AUTH_TOKEN"] = ""

        try:
            client = ScraperClient()
            # Client should fail because it's not configured
            with pytest.raises(SystemOperationException) as exc_info:
                await client.queue_career_scrape(
                    company_id="test",
                    company_name="Test",
                    career_page_url="https://test.com/careers",
                )
            assert "not configured" in str(exc_info.value).lower()
        finally:
            # Restore token
            if original_token:
                os.environ["SCRAPER_AUTH_TOKEN"] = original_token


class TestScraperClientNotFound:
    """Tests for 404 not found handling."""

    async def test_queue_job_detail_scrape_not_found(self):
        """Verify ResourceNotFoundException raised for dead listings."""
        client = ScraperClient()

        with pytest.raises(ResourceNotFoundException) as exc_info:
            await client.queue_job_detail_scrape(
                job_id="test-job-123",
                application_url="https://__not_found__.com/jobs/engineer",
            )

        assert "not found or removed" in str(exc_info.value).lower()
