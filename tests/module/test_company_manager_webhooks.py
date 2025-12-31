"""
Unit tests for scraper webhook handlers.

Tests:
- handle_career_scrape_result: upserts jobs, updates company status
- handle_career_scrape_failure: updates company error status
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.scraper_webhook_handler import (
    handle_career_scrape_result,
    handle_career_scrape_failure,
)


class TestHandleCareerScrapeResult:
    """Test handle_career_scrape_result webhook handler."""

    @pytest.mark.asyncio
    async def test_updates_company_status(self):
        """Webhook result updates company job_scrape_status to completed."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=[],
                        ats_type="greenhouse",
                        career_page_url="https://boards.greenhouse.io/stripe",
                    )

                    mock_companies.update.assert_called_once()
                    call_args = mock_companies.update.call_args
                    assert call_args[0][0] == "company-123"
                    update_data = call_args[0][1]
                    assert update_data["job_scrape_status"] == "completed"
                    assert update_data["scrape_job_id"] is None
                    assert update_data["ats_type"] == "greenhouse"
                    # When ats_type is present, URL is saved as job_board_url
                    assert update_data["job_board_url"] == "https://boards.greenhouse.io/stripe"
                    assert "career_page_url" not in update_data
                    assert "last_job_scrape_at" in update_data

    @pytest.mark.asyncio
    async def test_upserts_jobs(self):
        """Webhook result upserts jobs via bulk_upsert."""
        jobs = [
            {"title": "Backend Engineer", "application_url": "https://stripe.com/job/1"},
            {"title": "Frontend Engineer", "application_url": "https://stripe.com/job/2"},
        ]

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=jobs,
                        ats_type="greenhouse",
                        career_page_url="https://stripe.com/jobs",
                    )

                    mock_jobs.bulk_upsert.assert_called_once()
                    upserted_jobs = mock_jobs.bulk_upsert.call_args[0][0]
                    assert len(upserted_jobs) == 2
                    assert all(job["company_id"] == "company-123" for job in upserted_jobs)
                    assert all(job["scraper_source"] == "greenhouse" for job in upserted_jobs)

    @pytest.mark.asyncio
    async def test_deactivates_missing_jobs(self):
        """Jobs not in result are deactivated."""
        jobs = [
            {"title": "Backend Engineer", "application_url": "https://stripe.com/job/1"},
        ]

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=jobs,
                        ats_type=None,
                        career_page_url=None,
                    )

                    mock_jobs.deactivate_missing_jobs.assert_called_once_with(
                        "company-123", ["https://stripe.com/job/1"]
                    )

    @pytest.mark.asyncio
    async def test_handles_empty_jobs(self):
        """Empty jobs list doesn't call bulk_upsert."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=[],
                        ats_type="lever",
                        career_page_url=None,
                    )

                    mock_jobs.bulk_upsert.assert_not_called()
                    mock_jobs.deactivate_missing_jobs.assert_not_called()

    @pytest.mark.asyncio
    async def test_handles_none_jobs(self):
        """None jobs doesn't call bulk_upsert."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=None,
                        ats_type=None,
                        career_page_url=None,
                    )

                    mock_jobs.bulk_upsert.assert_not_called()
                    mock_jobs.deactivate_missing_jobs.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_null_ats_type(self):
        """Null ats_type is not included in update."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=[],
                        ats_type=None,
                        career_page_url="https://stripe.com/jobs",
                    )

                    update_data = mock_companies.update.call_args[0][1]
                    assert "ats_type" not in update_data
                    assert update_data["career_page_url"] == "https://stripe.com/jobs"

    @pytest.mark.asyncio
    async def test_uses_career_page_as_fallback_source(self):
        """Jobs use 'career_page' as scraper_source when ats_type is None."""
        jobs = [{"title": "Engineer", "application_url": "https://stripe.com/job/1"}]

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs:
                with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                    mock_companies.update = AsyncMock()
                    mock_jobs.bulk_upsert = AsyncMock()
                    mock_jobs.deactivate_missing_jobs = AsyncMock()

                    await handle_career_scrape_result(
                        company_id="company-123",
                        jobs=jobs,
                        ats_type=None,
                        career_page_url=None,
                    )

                    upserted_jobs = mock_jobs.bulk_upsert.call_args[0][0]
                    assert upserted_jobs[0]["scraper_source"] == "company_site"


class TestHandleCareerScrapeFailure:
    """Test handle_career_scrape_failure webhook handler."""

    @pytest.mark.asyncio
    async def test_updates_status_to_failed(self):
        """Failed scrape updates company status to failed."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                mock_companies.update = AsyncMock()

                await handle_career_scrape_failure(
                    company_id="company-123",
                    error="Connection timeout",
                )

                mock_companies.update.assert_called_once_with(
                    "company-123",
                    {
                        "job_scrape_status": "failed",
                        "scrape_job_id": None,
                        "scrape_started_at": None,
                        "job_scrape_error": "Connection timeout",
                    },
                )

    @pytest.mark.asyncio
    async def test_handles_none_error(self):
        """Handles None error message."""
        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:
            with patch("melting.api.routes.companies.publish_job_event", AsyncMock()):
                mock_companies.update = AsyncMock()

                await handle_career_scrape_failure(
                    company_id="company-123",
                    error=None,
                )

                update_data = mock_companies.update.call_args[0][1]
                assert update_data["job_scrape_error"] is None
