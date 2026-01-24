"""
Integration tests for ScraperClient using fake API server.

These tests verify the HTTP layer works correctly:
- Request serialization
- Response parsing
- Error handling
- Authentication
"""
import pytest
from datetime import datetime, timezone
from melting.connectors.scraper_client import ScraperClient
from melting.core.exceptions import SystemOperationException


class TestScraperClientCareer:
    """Tests for career scrape queueing."""

    async def test_queue_career_scrape_success(self):
        """Verify successful career scrape queueing."""
        client = ScraperClient()

        result = await client.queue_career_scrape(
            company_id="test-company-123",
            domain="acme.com",
            company_name="Acme Corp",
        )

        assert result["status"] == "queued"
        assert "job_id" in result
        assert result["is_duplicate"] is False

    async def test_queue_career_scrape_duplicate(self):
        """Verify duplicate detection."""
        client = ScraperClient()

        result = await client.queue_career_scrape(
            company_id="test-company-123",
            domain="__duplicate__.com",
            company_name="Duplicate Corp",
        )

        assert result["is_duplicate"] is True

    async def test_queue_career_scrape_rate_limited(self):
        """Verify 429 handling."""
        client = ScraperClient()

        with pytest.raises(SystemOperationException) as exc_info:
            await client.queue_career_scrape(
                company_id="test-company-123",
                domain="__rate_limit__.com",
                company_name="Rate Limited Corp",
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


class TestScraperClientSiteCrawl:
    """Tests for site crawl queueing."""

    async def test_queue_site_crawl_success(self):
        """Verify successful site crawl queueing."""
        client = ScraperClient()

        result = await client.queue_site_crawl(
            company_id="test-company-123",
            domain="acme.com",
        )

        assert result["status"] == "queued"
        assert "job_id" in result
        assert result["is_duplicate"] is False


class TestScraperClientGallery:
    """Tests for gallery scraping."""

    async def test_scrape_gallery_success(self):
        """Verify gallery scrape returns items."""
        client = ScraperClient()

        result = await client.scrape_gallery(
            cutoff_time=datetime(2024, 1, 1, tzinfo=timezone.utc)
        )

        assert len(result) > 0
        assert result[0]["name"] == "Test Startup"
        assert result[0]["domain"] == "teststartup.com"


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
                    domain="test.com",
                    company_name="Test",
                )
            assert "not configured" in str(exc_info.value).lower()
        finally:
            # Restore token
            if original_token:
                os.environ["SCRAPER_AUTH_TOKEN"] = original_token
