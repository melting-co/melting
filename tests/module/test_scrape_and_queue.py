"""
Module tests for the scrape_and_queue orchestrator.

Tests deduplication logic, Apollo matching, and queue orchestration
without making real API calls.
"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

from melting.tasks.daily_intelligence.scrape_and_queue import (
    deduplicate_by_domain,
    find_domain_match,
    queue_for_enrichment,
)


class TestDeduplicateByDomain:
    """Test company deduplication logic"""

    def test_single_company(self):
        """Test single company passes through"""
        companies = [{
            'name': 'Stripe',
            'domain': 'stripe.com',
            'source': 'startups_gallery_news',
            'event_date': datetime(2025, 12, 1),
            'slug': 'stripe',
        }]

        result = deduplicate_by_domain(companies)

        assert len(result) == 1
        assert 'stripe.com' in result
        assert result['stripe.com']['sources'] == ['startups_gallery_news']

    def test_duplicate_domain_merges_sources(self):
        """Test same domain from multiple sources merges"""
        companies = [
            {
                'name': 'Stripe',
                'domain': 'stripe.com',
                'source': 'startups_gallery_news',
                'event_date': datetime(2025, 12, 5),
                'slug': 'stripe',
            },
            {
                'name': 'Stripe Inc',
                'domain': 'stripe.com',
                'source': 'startups_gallery_jobs',
                'event_date': datetime(2025, 12, 1),
                'slug': 'stripe',
            },
        ]

        result = deduplicate_by_domain(companies)

        assert len(result) == 1
        assert 'stripe.com' in result
        assert 'startups_gallery_news' in result['stripe.com']['sources']
        assert 'startups_gallery_jobs' in result['stripe.com']['sources']

    def test_keeps_earliest_event_date(self):
        """Test deduplication keeps earliest event date"""
        companies = [
            {
                'name': 'Stripe',
                'domain': 'stripe.com',
                'source': 'news',
                'event_date': datetime(2025, 12, 10),
                'slug': 'stripe',
            },
            {
                'name': 'Stripe',
                'domain': 'stripe.com',
                'source': 'jobs',
                'event_date': datetime(2025, 12, 1),  # Earlier
                'slug': 'stripe',
            },
        ]

        result = deduplicate_by_domain(companies)

        assert result['stripe.com']['event_date'] == datetime(2025, 12, 1)

    def test_merges_funding_info(self):
        """Test funding info is merged from multiple sources"""
        companies = [
            {
                'name': 'Startup',
                'domain': 'startup.com',
                'source': 'jobs',
                'event_date': datetime(2025, 12, 1),
                'slug': 'startup',
                # No funding info from jobs
            },
            {
                'name': 'Startup',
                'domain': 'startup.com',
                'source': 'news',
                'event_date': datetime(2025, 12, 5),
                'slug': 'startup',
                'funding_amount': '50M',
                'funding_round': 'Series B',
            },
        ]

        result = deduplicate_by_domain(companies)

        assert result['startup.com']['funding_amount'] == '50M'
        assert result['startup.com']['funding_round'] == 'Series B'

    def test_multiple_unique_companies(self):
        """Test multiple companies with different domains"""
        companies = [
            {
                'name': 'Stripe',
                'domain': 'stripe.com',
                'source': 'news',
                'event_date': datetime(2025, 12, 1),
                'slug': 'stripe',
            },
            {
                'name': 'Plaid',
                'domain': 'plaid.com',
                'source': 'news',
                'event_date': datetime(2025, 12, 2),
                'slug': 'plaid',
            },
        ]

        result = deduplicate_by_domain(companies)

        assert len(result) == 2
        assert 'stripe.com' in result
        assert 'plaid.com' in result


class TestFindDomainMatch:
    """Test Apollo domain matching logic"""

    def test_exact_match(self):
        """Test exact domain match"""
        apollo_results = [
            {'domain': 'stripe.com', 'apollo_id': 'apollo-1', 'name': 'Stripe'},
            {'domain': 'plaid.com', 'apollo_id': 'apollo-2', 'name': 'Plaid'},
        ]

        result = find_domain_match(apollo_results, 'stripe.com')

        assert result is not None
        assert result['apollo_id'] == 'apollo-1'
        assert result['match_type'] == 'exact'

    def test_fuzzy_match_same_root(self):
        """Test fuzzy match with same root domain"""
        apollo_results = [
            {'domain': 'quilt.co', 'apollo_id': 'apollo-1', 'name': 'Quilt'},
        ]

        result = find_domain_match(apollo_results, 'quilt.com')

        assert result is not None
        assert result['match_type'] == 'fuzzy'

    def test_no_match(self):
        """Returns None when target domain not found in Apollo results"""
        apollo_results = [
            {'domain': 'stripe.com', 'apollo_id': 'apollo-1', 'name': 'Stripe'},
        ]

        result = find_domain_match(apollo_results, 'plaid.com')

        assert result is None

    def test_empty_results(self):
        """Test empty Apollo results returns None"""
        result = find_domain_match([], 'stripe.com')
        assert result is None

    def test_www_normalization(self):
        """Test www prefix is normalized"""
        apollo_results = [
            {'domain': 'www.stripe.com', 'apollo_id': 'apollo-1', 'name': 'Stripe'},
        ]

        result = find_domain_match(apollo_results, 'stripe.com')

        assert result is not None
        assert result['match_type'] == 'exact'


class TestQueueForEnrichment:
    """Test enrichment queue orchestration"""

    @pytest.mark.asyncio
    async def test_skips_already_queued_today(self):
        """Test companies already queued today are skipped"""
        with patch('melting.tasks.daily_intelligence.scrape_and_queue.enrichment_queue_dao') as mock_queue_dao:
            with patch('melting.tasks.daily_intelligence.scrape_and_queue.companies_dao'):
                mock_queue_dao.exists_for_today = AsyncMock(return_value=True)

                companies = {
                    'stripe.com': {
                        'name': 'Stripe',
                        'domain': 'stripe.com',
                        'source': 'news',
                        'sources': ['news'],
                        'event_date': datetime(2025, 12, 1),
                        'slug': 'stripe',
                    }
                }

                count = await queue_for_enrichment(companies)

                assert count == 0
                mock_queue_dao.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_uses_cached_apollo_data(self):
        """Test cached Apollo data skips API call"""
        with patch('melting.tasks.daily_intelligence.scrape_and_queue.enrichment_queue_dao') as mock_queue_dao:
            with patch('melting.tasks.daily_intelligence.scrape_and_queue.companies_dao') as mock_companies_dao:
                with patch('melting.tasks.daily_intelligence.scrape_and_queue.apollo_client') as mock_apollo:
                    mock_queue_dao.exists_for_today = AsyncMock(return_value=False)
                    mock_queue_dao.create = AsyncMock()

                    # Simulate existing company with Apollo data
                    existing_company = MagicMock()
                    existing_company.apollo_organization_id = 'apollo-123'
                    existing_company.name = 'Stripe'
                    mock_companies_dao.get_by_domain = AsyncMock(return_value=existing_company)

                    companies = {
                        'stripe.com': {
                            'name': 'Stripe',
                            'domain': 'stripe.com',
                            'sources': ['news'],
                            'event_date': datetime(2025, 12, 1),
                            'slug': 'stripe',
                        }
                    }

                    count = await queue_for_enrichment(companies)

                    assert count == 1
                    # Apollo API should NOT be called (cache hit)
                    mock_apollo.search_organizations.assert_not_called()
                    # Queue should be called
                    mock_queue_dao.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_calls_apollo_when_no_cache(self):
        """Test Apollo API is called when no cached data"""
        with patch('melting.tasks.daily_intelligence.scrape_and_queue.enrichment_queue_dao') as mock_queue_dao:
            with patch('melting.tasks.daily_intelligence.scrape_and_queue.companies_dao') as mock_companies_dao:
                with patch('melting.tasks.daily_intelligence.scrape_and_queue.apollo_client') as mock_apollo:
                    with patch('melting.tasks.daily_intelligence.scrape_and_queue.asyncio.sleep', new_callable=AsyncMock):
                        mock_queue_dao.exists_for_today = AsyncMock(return_value=False)
                        mock_queue_dao.create = AsyncMock()
                        mock_companies_dao.get_by_domain = AsyncMock(return_value=None)

                        # Apollo returns a match
                        mock_apollo.search_organizations = AsyncMock(return_value=[
                            {'domain': 'stripe.com', 'apollo_id': 'apollo-123', 'name': 'Stripe Inc'}
                        ])

                        companies = {
                            'stripe.com': {
                                'name': 'Stripe',
                                'domain': 'stripe.com',
                                'sources': ['news'],
                                'event_date': datetime(2025, 12, 1),
                                'slug': 'stripe',
                            }
                        }

                        count = await queue_for_enrichment(companies)

                        assert count == 1
                        mock_apollo.search_organizations.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_apollo_api_error(self):
        """Test Apollo API errors are handled gracefully"""
        with patch('melting.tasks.daily_intelligence.scrape_and_queue.enrichment_queue_dao') as mock_queue_dao:
            with patch('melting.tasks.daily_intelligence.scrape_and_queue.companies_dao') as mock_companies_dao:
                with patch('melting.tasks.daily_intelligence.scrape_and_queue.apollo_client') as mock_apollo:
                    with patch('melting.tasks.daily_intelligence.scrape_and_queue.asyncio.sleep', new_callable=AsyncMock):
                        mock_queue_dao.exists_for_today = AsyncMock(return_value=False)
                        mock_queue_dao.create = AsyncMock()
                        mock_companies_dao.get_by_domain = AsyncMock(return_value=None)

                        # Apollo raises an error
                        mock_apollo.search_organizations = AsyncMock(
                            side_effect=Exception("API rate limit exceeded")
                        )

                        companies = {
                            'stripe.com': {
                                'name': 'Stripe',
                                'domain': 'stripe.com',
                                'sources': ['news'],
                                'event_date': datetime(2025, 12, 1),
                                'slug': 'stripe',
                            }
                        }

                        # Should not raise, should continue and queue without Apollo match
                        count = await queue_for_enrichment(companies)

                        assert count == 1
                        # Verify queued with error info
                        call_args = mock_queue_dao.create.call_args
                        source_data = call_args.kwargs['source_data']
                        assert source_data['apollo_match'] is False
                        assert 'apollo_error' in source_data

    @pytest.mark.asyncio
    async def test_queues_without_apollo_match(self):
        """Test company is queued even without Apollo match"""
        with patch('melting.tasks.daily_intelligence.scrape_and_queue.enrichment_queue_dao') as mock_queue_dao:
            with patch('melting.tasks.daily_intelligence.scrape_and_queue.companies_dao') as mock_companies_dao:
                with patch('melting.tasks.daily_intelligence.scrape_and_queue.apollo_client') as mock_apollo:
                    with patch('melting.tasks.daily_intelligence.scrape_and_queue.asyncio.sleep', new_callable=AsyncMock):
                        mock_queue_dao.exists_for_today = AsyncMock(return_value=False)
                        mock_queue_dao.create = AsyncMock()
                        mock_companies_dao.get_by_domain = AsyncMock(return_value=None)

                        # Apollo returns no match
                        mock_apollo.search_organizations = AsyncMock(return_value=[])

                        companies = {
                            'newstartup.com': {
                                'name': 'New Startup',
                                'domain': 'newstartup.com',
                                'sources': ['jobs'],
                                'event_date': datetime(2025, 12, 1),
                                'slug': 'newstartup',
                            }
                        }

                        count = await queue_for_enrichment(companies)

                        assert count == 1
                        mock_queue_dao.create.assert_called_once()
