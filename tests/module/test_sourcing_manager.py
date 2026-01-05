"""Module tests for SourcingManager"""
import pytest
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.sourcing.sourcing_manager import SourcingManager


def create_mock_company_dict(
    company_id: str = "company-123",
    name: str = "Acme Corp",
    domain: str = "acme.com",
    enriched_at=None,
) -> dict:
    """Create a mock company dict for testing (matches company_manager.create return type)"""
    return {
        "id": company_id,
        "name": name,
        "domain": domain,
        "enriched_at": enriched_at,
    }


class TestSourcingManagerGetReports:
    """Test get_reports functionality"""

    @pytest.mark.asyncio
    async def test_get_reports_success(self):
        """Test getting daily intelligence reports"""
        manager = SourcingManager()

        with patch("melting.core.dao.intelligence_dao.intelligence_dao.count_reports", new_callable=AsyncMock) as mock_count, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.get_reports", new_callable=AsyncMock) as mock_get:
            mock_count.return_value = 10
            mock_get.return_value = [
                {"date": date.today(), "companies_scraped": 50},
                {"date": date.today(), "companies_scraped": 45},
            ]

            result = await manager.get_reports(limit=5)

            assert result["total_count"] == 10
            assert len(result["reports"]) == 2

    @pytest.mark.asyncio
    async def test_get_reports_empty(self):
        """Test getting reports when none exist"""
        manager = SourcingManager()

        with patch("melting.core.dao.intelligence_dao.intelligence_dao.count_reports", new_callable=AsyncMock) as mock_count, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.get_reports", new_callable=AsyncMock) as mock_get:
            mock_count.return_value = 0
            mock_get.return_value = []

            result = await manager.get_reports(limit=10)

            assert result["total_count"] == 0
            assert result["reports"] == []

    @pytest.mark.asyncio
    async def test_get_reports_respects_limit(self):
        """Test that limit is respected"""
        manager = SourcingManager()

        with patch("melting.core.dao.intelligence_dao.intelligence_dao.count_reports", new_callable=AsyncMock) as mock_count, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.get_reports", new_callable=AsyncMock) as mock_get:
            mock_count.return_value = 100
            mock_get.return_value = []

            await manager.get_reports(limit=5)

            mock_get.assert_called_once_with(limit=5)


class TestSourcingManagerProcessDiscoveredCompanies:
    """Test process_discovered_companies functionality"""

    @pytest.mark.asyncio
    async def test_process_discovered_companies_new_company(self):
        """Test processing a new company"""
        manager = SourcingManager()
        mock_company = create_mock_company_dict(enriched_at=datetime.utcnow())

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_create.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "discovery_status": "cached"}  # not pending, so no waiting
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}, {"id": "job-3"}, {"id": "job-4"}, {"id": "job-5"}]

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            assert result["companies_processed"] == 1
            assert result["jobs_discovered"] == 5
            # Verify create was called with domain only
            mock_create.assert_called_once_with("acme.com")

    @pytest.mark.asyncio
    async def test_process_discovered_companies_existing_company(self):
        """Test processing an existing company (returned from create)"""
        manager = SourcingManager()
        mock_company = create_mock_company_dict(enriched_at=None)

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_create.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}, {"id": "job-3"}]

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            # Company was found/created, so processed
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_deduplicates(self):
        """Test that duplicate domains are deduplicated"""
        manager = SourcingManager()
        mock_company = create_mock_company_dict()

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_create.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = []

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp 1", "domain": "acme.com"},
                {"name": "Acme Corp 2", "domain": "acme.com"},  # Duplicate domain
            ])

            # Only one unique domain should be processed
            assert result["companies_processed"] == 1
            # create should only be called once (for the deduplicated domain)
            mock_create.assert_called_once_with("acme.com")

    @pytest.mark.asyncio
    async def test_process_discovered_companies_handles_errors(self):
        """Test that errors for one company don't stop processing others"""
        manager = SourcingManager()
        mock_company = create_mock_company_dict(company_id="good-123", name="Good Corp", domain="good.com")

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            # First company errors, second succeeds
            mock_create.side_effect = [Exception("API Error"), mock_company]
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}]

            result = await manager.process_discovered_companies([
                {"name": "Error Corp", "domain": "error.com"},
                {"name": "Good Corp", "domain": "good.com"},
            ])

            # Only one company successfully processed
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_skips_apollo_not_found(self):
        """Test that companies not in Apollo are skipped (ValidationException)"""
        from melting.core.exceptions import ValidationException

        manager = SourcingManager()
        mock_company = create_mock_company_dict(company_id="good-123", name="Good Corp", domain="good.com")

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            # First company not in Apollo (ValidationException), second succeeds
            mock_create.side_effect = [
                ValidationException("Could not find company for domain: unknown.com"),
                mock_company,
            ]
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}]

            result = await manager.process_discovered_companies([
                {"name": "Unknown Corp", "domain": "unknown.com"},
                {"name": "Good Corp", "domain": "good.com"},
            ])

            # Only one company successfully processed (unknown.com was skipped)
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_updates_report(self):
        """Test that daily intelligence report is updated"""
        manager = SourcingManager()
        mock_company = create_mock_company_dict(enriched_at=datetime.utcnow())

        with patch("melting.core.company.company_manager.company_manager.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock) as mock_report:

            mock_create.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}, {"id": "job-3"}, {"id": "job-4"}, {"id": "job-5"}]

            await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            mock_report.assert_called_once()
            call_args = mock_report.call_args
            assert call_args[1]["report_date"] == date.today()
            assert call_args[1]["companies_scraped"] == 1
            assert call_args[1]["companies_matched"] == 1
            assert call_args[1]["jobs_discovered"] == 5


