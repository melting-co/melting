"""Module tests for SourcingManager"""
import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.sourcing.sourcing_manager import SourcingManager, _domains_match


def create_mock_company(
    company_id: str = "company-123",
    name: str = "Acme Corp",
    domain: str = "acme.com",
    enriched_at=None,
) -> MagicMock:
    """Create a mock Company object for testing"""
    company = MagicMock()
    company.id = company_id
    company.name = name
    company.domain = domain
    company.enriched_at = enriched_at
    return company


class TestDomainsMatch:
    """Test _domains_match helper function"""

    def test_exact_match(self):
        """Test exact domain match"""
        match, match_type = _domains_match("acme.com", "acme.com")
        assert match is True
        assert match_type == "exact"

    def test_exact_match_with_www(self):
        """Test exact match ignoring www prefix"""
        match, match_type = _domains_match("www.acme.com", "acme.com")
        assert match is True
        assert match_type == "exact"

    def test_exact_match_case_insensitive(self):
        """Test exact match is case insensitive"""
        match, match_type = _domains_match("ACME.com", "acme.COM")
        assert match is True
        assert match_type == "exact"

    def test_fuzzy_match(self):
        """Test fuzzy match on root domain"""
        match, match_type = _domains_match("acme.com", "acme.io")
        assert match is True
        assert match_type == "fuzzy"

    def test_no_match(self):
        """Test non-matching domains"""
        match, match_type = _domains_match("acme.com", "globex.com")
        assert match is False
        assert match_type == "none"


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
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.connectors.apollo_client.apollo_client.search_organizations", new_callable=AsyncMock) as mock_search, \
             patch("melting.core.dao.companies_dao.companies_dao.create", new_callable=AsyncMock) as mock_create, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock) as mock_intel, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_get.return_value = None
            mock_search.return_value = []
            mock_create.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}  # source != queued, so no waiting
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}, {"id": "job-3"}, {"id": "job-4"}, {"id": "job-5"}]

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            assert result["companies_processed"] == 1
            assert result["jobs_discovered"] == 5

    @pytest.mark.asyncio
    async def test_process_discovered_companies_existing_company(self):
        """Test processing an existing company (cache hit)"""
        manager = SourcingManager()
        mock_company = create_mock_company(enriched_at=None)

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock), \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_get.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}, {"id": "job-3"}]

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            # Company was found in cache, so still processed
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_deduplicates(self):
        """Test that duplicate domains are deduplicated"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock), \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_get.return_value = mock_company
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = []

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp 1", "domain": "acme.com"},
                {"name": "Acme Corp 2", "domain": "acme.com"},  # Duplicate domain
            ])

            # Only one unique domain should be processed
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_handles_errors(self):
        """Test that errors for one company don't stop processing others"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock), \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            # First company errors, second succeeds
            mock_get.side_effect = [Exception("API Error"), mock_company]
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}, {"id": "job-2"}]

            result = await manager.process_discovered_companies([
                {"name": "Error Corp", "domain": "error.com"},
                {"name": "Good Corp", "domain": "good.com"},
            ])

            # Only one company successfully processed
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_enrichment_failure(self):
        """Test that enrichment failure doesn't stop processing"""
        manager = SourcingManager()
        mock_company = create_mock_company(enriched_at=None)

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock) as mock_intel, \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock):

            mock_get.return_value = mock_company
            mock_intel.side_effect = Exception("Enrichment failed")
            mock_jobs.return_value = {"count": 0, "source": "cache"}
            mock_get_jobs.return_value = [{"id": "job-1"}]

            result = await manager.process_discovered_companies([
                {"name": "Acme Corp", "domain": "acme.com"}
            ])

            # Company should still be processed despite enrichment failure
            assert result["companies_processed"] == 1

    @pytest.mark.asyncio
    async def test_process_discovered_companies_updates_report(self):
        """Test that daily intelligence report is updated"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.company.company_manager.company_manager.get_intel", new_callable=AsyncMock), \
             patch("melting.core.company.company_manager.company_manager.find_jobs", new_callable=AsyncMock) as mock_jobs, \
             patch("melting.core.dao.jobs_dao.jobs_dao.get_active_by_company_with_tracking", new_callable=AsyncMock) as mock_get_jobs, \
             patch("melting.core.dao.intelligence_dao.intelligence_dao.create_or_update_report", new_callable=AsyncMock) as mock_report:

            mock_get.return_value = mock_company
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


class TestSourcingManagerFindOrCreateCompany:
    """Test _find_or_create_company functionality"""

    @pytest.mark.asyncio
    async def test_find_or_create_finds_existing(self):
        """Test finding an existing company"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_company

            company, is_new = await manager._find_or_create_company({
                "name": "Acme Corp",
                "domain": "acme.com",
            })

            assert is_new is False
            assert company.name == "Acme Corp"

    @pytest.mark.asyncio
    async def test_find_or_create_creates_new(self):
        """Test creating a new company"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.connectors.apollo_client.apollo_client.search_organizations", new_callable=AsyncMock) as mock_search, \
             patch("melting.core.dao.companies_dao.companies_dao.create", new_callable=AsyncMock) as mock_create:

            mock_get.return_value = None
            mock_search.return_value = []
            mock_create.return_value = mock_company

            company, is_new = await manager._find_or_create_company({
                "name": "Acme Corp",
                "domain": "acme.com",
            })

            assert is_new is True
            mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_or_create_with_apollo_match(self):
        """Test creating new company with Apollo org ID"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.connectors.apollo_client.apollo_client.search_organizations", new_callable=AsyncMock) as mock_search, \
             patch("melting.core.dao.companies_dao.companies_dao.create", new_callable=AsyncMock) as mock_create:

            mock_get.return_value = None
            mock_search.return_value = [
                {"apollo_id": "apollo-123", "domain": "acme.com"}
            ]
            mock_create.return_value = mock_company

            await manager._find_or_create_company({
                "name": "Acme Corp",
                "domain": "acme.com",
            })

            # Verify apollo_organization_id was passed to create
            create_call = mock_create.call_args
            assert create_call[0][0]["apollo_organization_id"] == "apollo-123"

    @pytest.mark.asyncio
    async def test_find_or_create_apollo_search_fails(self):
        """Test that Apollo search failure doesn't stop company creation"""
        manager = SourcingManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao.get_by_domain", new_callable=AsyncMock) as mock_get, \
             patch("melting.connectors.apollo_client.apollo_client.search_organizations", new_callable=AsyncMock) as mock_search, \
             patch("melting.core.dao.companies_dao.companies_dao.create", new_callable=AsyncMock) as mock_create:

            mock_get.return_value = None
            mock_search.side_effect = Exception("API Error")
            mock_create.return_value = mock_company

            company, is_new = await manager._find_or_create_company({
                "name": "Acme Corp",
                "domain": "acme.com",
            })

            # Company should still be created despite Apollo failure
            assert is_new is True
            mock_create.assert_called_once()
