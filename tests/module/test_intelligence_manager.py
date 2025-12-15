"""Module tests for IntelligenceManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

from melting.core.dao.models import Company
from melting.core.intelligence.intelligence_manager import (
    intelligence_manager,
    _domains_match,
)


class TestDomainsMatch:
    """Test domain matching logic"""

    def test_exact_match(self):
        """Exact domains should match"""
        result, match_type = _domains_match("stripe.com", "stripe.com")
        assert result is True
        assert match_type == "exact"

    def test_exact_match_with_www(self):
        """Domains with/without www should match exactly"""
        result, match_type = _domains_match("www.stripe.com", "stripe.com")
        assert result is True
        assert match_type == "exact"

    def test_fuzzy_match_same_root(self):
        """Same root domain with different TLD should fuzzy match"""
        result, match_type = _domains_match("quilt.com", "quilt.co")
        assert result is True
        assert match_type == "fuzzy"

    def test_no_match_different_roots(self):
        """Different root domains should not match"""
        result, match_type = _domains_match("stripe.com", "square.com")
        assert result is False
        assert match_type == "none"

    def test_case_insensitive(self):
        """Match should be case insensitive"""
        result, match_type = _domains_match("Stripe.com", "STRIPE.COM")
        assert result is True
        assert match_type == "exact"


class TestFindOrCreateCompany:
    """Test company find/create logic"""

    @pytest.mark.asyncio
    async def test_returns_existing_company(self):
        """Returns existing company when found by domain"""
        mock_company = Company(
            id="existing-id",
            name="Existing Corp",
            domain="existing.com",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        with patch(
            'melting.core.intelligence.intelligence_manager.companies_dao'
        ) as mock_dao:
            mock_dao.get_by_domain = AsyncMock(return_value=mock_company)

            data = {'name': 'Existing Corp', 'domain': 'existing.com'}
            company, is_new = await intelligence_manager._find_or_create_company(data)

            assert company.id == "existing-id"
            assert is_new is False
            mock_dao.get_by_domain.assert_called_once_with("existing.com")
            mock_dao.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_new_company_with_apollo_match(self):
        """Creates new company with Apollo org ID when domain matches"""
        mock_company = Company(
            id="new-id",
            name="New Corp",
            domain="new.com",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        with patch(
            'melting.core.intelligence.intelligence_manager.companies_dao'
        ) as mock_dao, patch(
            'melting.core.intelligence.intelligence_manager.apollo_client'
        ) as mock_apollo:
            mock_dao.get_by_domain = AsyncMock(return_value=None)
            mock_dao.create = AsyncMock(return_value=mock_company)
            mock_apollo.search_organizations = AsyncMock(return_value=[
                {'apollo_id': 'apollo-123', 'domain': 'new.com', 'name': 'New Corp'}
            ])

            data = {'name': 'New Corp', 'domain': 'new.com'}
            company, is_new = await intelligence_manager._find_or_create_company(data)

            assert company.id == "new-id"
            assert is_new is True
            mock_dao.create.assert_called_once()
            create_call = mock_dao.create.call_args[0][0]
            assert create_call['apollo_organization_id'] == 'apollo-123'

    @pytest.mark.asyncio
    async def test_creates_company_without_apollo_on_error(self):
        """Creates company without Apollo ID when Apollo search fails"""
        mock_company = Company(
            id="new-id",
            name="New Corp",
            domain="new.com",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        with patch(
            'melting.core.intelligence.intelligence_manager.companies_dao'
        ) as mock_dao, patch(
            'melting.core.intelligence.intelligence_manager.apollo_client'
        ) as mock_apollo:
            mock_dao.get_by_domain = AsyncMock(return_value=None)
            mock_dao.create = AsyncMock(return_value=mock_company)
            mock_apollo.search_organizations = AsyncMock(
                side_effect=Exception("Apollo API error")
            )

            data = {'name': 'New Corp', 'domain': 'new.com'}
            company, is_new = await intelligence_manager._find_or_create_company(data)

            assert company.id == "new-id"
            assert is_new is True
            create_call = mock_dao.create.call_args[0][0]
            assert create_call['apollo_organization_id'] is None


class TestGetReports:
    """Test reports retrieval"""

    @pytest.mark.asyncio
    async def test_returns_reports_with_count(self):
        """Returns reports list with total count"""
        mock_reports = [
            {'id': '1', 'report_date': '2024-01-01'},
            {'id': '2', 'report_date': '2024-01-02'},
        ]

        with patch(
            'melting.core.intelligence.intelligence_manager.daily_intelligence_dao'
        ) as mock_dao:
            mock_dao.count_reports = AsyncMock(return_value=10)
            mock_dao.get_reports = AsyncMock(return_value=mock_reports)

            result = await intelligence_manager.get_reports(limit=5)

            assert result['total_count'] == 10
            assert len(result['reports']) == 2
            mock_dao.get_reports.assert_called_once_with(limit=5)

    @pytest.mark.asyncio
    async def test_limits_to_total_count(self):
        """Limit is capped at total available reports"""
        with patch(
            'melting.core.intelligence.intelligence_manager.daily_intelligence_dao'
        ) as mock_dao:
            mock_dao.count_reports = AsyncMock(return_value=3)
            mock_dao.get_reports = AsyncMock(return_value=[])

            await intelligence_manager.get_reports(limit=100)

            mock_dao.get_reports.assert_called_once_with(limit=3)


class TestRunDailyIntelligence:
    """Test full pipeline execution"""

    @pytest.mark.asyncio
    async def test_raises_on_scraper_failure(self):
        """Pipeline fails fast when scraper fails"""
        from melting.core.exceptions import SystemOperationException

        with patch(
            'melting.core.intelligence.intelligence_manager.StartupsGalleryScraper'
        ) as mock_scraper_class:
            mock_scraper = MagicMock()
            mock_scraper.run_incremental_scrape = AsyncMock(
                side_effect=Exception("Browser crashed")
            )
            mock_scraper_class.return_value = mock_scraper

            with pytest.raises(SystemOperationException, match="scraper failed"):
                await intelligence_manager.run_daily_intelligence()

    @pytest.mark.asyncio
    async def test_continues_on_single_company_failure(self):
        """Pipeline continues processing when one company fails"""
        mock_company = Company(
            id="company-id",
            name="Good Corp",
            domain="good.com",
            enriched_at=datetime.now(),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        with patch(
            'melting.core.intelligence.intelligence_manager.StartupsGalleryScraper'
        ) as mock_scraper_class, patch(
            'melting.core.intelligence.intelligence_manager.companies_dao'
        ) as mock_companies_dao, patch(
            'melting.core.intelligence.intelligence_manager.daily_intelligence_dao'
        ) as mock_daily_dao, patch(
            'melting.core.intelligence.intelligence_manager.job_manager'
        ) as mock_job_manager:
            mock_scraper = MagicMock()
            mock_scraper.run_incremental_scrape = AsyncMock(return_value=[
                {'name': 'Bad Corp', 'domain': 'bad.com'},
                {'name': 'Good Corp', 'domain': 'good.com'},
            ])
            mock_scraper_class.return_value = mock_scraper

            # First company fails, second succeeds
            mock_companies_dao.get_by_domain = AsyncMock(side_effect=[
                Exception("DB error"),
                mock_company
            ])
            mock_job_manager.find_jobs_for_company = AsyncMock(return_value={
                'scrape_info': {'total_jobs_found': 5}
            })
            mock_daily_dao.create_or_update_report = AsyncMock()

            result = await intelligence_manager.run_daily_intelligence()

            assert result['companies_processed'] == 1
            assert result['jobs_discovered'] == 5
            mock_daily_dao.create_or_update_report.assert_called_once()
