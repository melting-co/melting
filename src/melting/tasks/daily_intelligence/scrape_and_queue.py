"""
Scrape and Queue - Generic Orchestrator for Daily Intelligence Pipeline

Runs all enabled scrapers, deduplicates results, matches with Apollo,
and queues companies for enrichment.

Usage:
    python -m melting.tasks.daily_intelligence.scrape_and_queue
"""

import asyncio
from typing import Any, Dict, List

from melting.connectors.apollo_client import apollo_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.enrichment_queue_dao import enrichment_queue_dao
from melting.core.infrastructure.logging import app_logger
from melting.scrapers.startups_gallery.helpers import domains_match
from melting.scrapers.startups_gallery.scraper import StartupsGalleryScraper


def deduplicate_by_domain(companies: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Deduplicate companies from all sources by domain.

    If same company appears from multiple sources, merge their metadata
    and track all sources.

    Args:
        companies: List of company dicts from scrapers

    Returns:
        Dict mapping domain -> company data with merged sources
    """
    companies_by_domain: Dict[str, Dict[str, Any]] = {}

    for company in companies:
        domain = company['domain']

        if domain not in companies_by_domain:
            companies_by_domain[domain] = {
                **company,
                'sources': [company['source']]
            }
        else:
            # Same company from multiple sources - merge
            existing = companies_by_domain[domain]
            existing['sources'].append(company['source'])

            # Keep the earliest event date
            if company['event_date'] < existing['event_date']:
                existing['event_date'] = company['event_date']

            # Merge funding info if available
            if company.get('funding_amount') and not existing.get('funding_amount'):
                existing['funding_amount'] = company['funding_amount']
                existing['funding_round'] = company.get('funding_round')

    return companies_by_domain


def find_domain_match(
    apollo_results: List[Dict[str, Any]],
    target_domain: str
) -> Dict[str, Any] | None:
    """
    Find matching Apollo result by domain.

    Supports both exact and fuzzy matching (same root domain).

    Args:
        apollo_results: List of results from Apollo search
        target_domain: Domain to match against

    Returns:
        Matching Apollo result or None
    """
    for result in apollo_results:
        apollo_domain = result['domain']
        is_match, match_type = domains_match(target_domain, apollo_domain)

        if is_match:
            result['match_type'] = match_type
            return result

    return None


async def queue_for_enrichment(
    companies_by_domain: Dict[str, Dict[str, Any]]
) -> int:
    """
    Match companies with Apollo and queue for enrichment.

    Checks for existing Apollo data in DB before making API calls.

    Args:
        companies_by_domain: Deduplicated companies

    Returns:
        Number of companies queued
    """
    queued_count = 0
    api_calls = 0
    cache_hits = 0

    for domain, company in companies_by_domain.items():
        # Check if already queued today
        if await enrichment_queue_dao.exists_for_today(domain):
            app_logger.debug(f"Already queued today: {company['name']} ({domain})")
            continue

        # Build base source_data (common to all cases)
        source_data = {
            'event_date': company['event_date'].isoformat(),
            'funding_amount': company.get('funding_amount'),
            'funding_round': company.get('funding_round'),
        }

        # Check if we already have this company with Apollo data (skip API call)
        existing = await companies_dao.get_by_domain(domain)
        if existing and existing.apollo_organization_id:
            cache_hits += 1
            source_data.update({
                'apollo_id': existing.apollo_organization_id,
                'apollo_name': existing.name,
                'match_type': 'cached',
            })
            match_type = 'cached'
        else:
            # No cached data - search Apollo by name
            api_calls += 1
            try:
                apollo_results = await apollo_client.search_organizations(
                    query=company['name'],
                    limit=5
                )
                match = find_domain_match(apollo_results, domain)

                if match:
                    source_data.update({
                        'apollo_id': match['apollo_id'],
                        'apollo_name': match['name'],
                        'match_type': match['match_type'],
                    })
                    match_type = match['match_type']
                else:
                    source_data['apollo_match'] = False
                    match_type = None

            except Exception as e:
                app_logger.error(f"Apollo API error for {company['name']}: {e}")
                source_data['apollo_match'] = False
                source_data['apollo_error'] = str(e)
                match_type = None

            # Rate limiting for Apollo API
            await asyncio.sleep(1.5)

        # Queue for enrichment
        await enrichment_queue_dao.create(
            company_name=company['name'],
            company_domain=domain,
            sources=company['sources'],
            profile_url=f"https://startups.gallery/companies/{company['slug']}",
            source_data=source_data,
        )
        queued_count += 1

        if match_type:
            app_logger.info(f"Queued: {company['name']} ({domain}) - Apollo match: {match_type}")
        else:
            app_logger.warning(f"Queued without Apollo match: {company['name']} ({domain})")

    app_logger.info(f"Apollo lookups: {api_calls} API calls, {cache_hits} cache hits")
    return queued_count


async def main():
    """
    Run incremental scrape across all enabled sources.

    Steps:
    1. Run each scraper's incremental scrape
    2. Deduplicate by domain across all sources
    3. Match with Apollo
    4. Queue for enrichment
    """
    app_logger.info("=" * 60)
    app_logger.info("Daily Intelligence Pipeline - Scrape and Queue")
    app_logger.info("=" * 60)

    # Initialize scrapers (add more here as they're built)
    scrapers = [
        StartupsGalleryScraper(),
        # TechCrunchScraper(),  # Future
        # YCombinatorScraper(),  # Future
    ]

    # Run all scrapers
    all_companies: List[Dict[str, Any]] = []

    for scraper in scrapers:
        app_logger.info(f"Running scraper: {scraper.scraper_name}")
        companies = await scraper.run_incremental_scrape()
        all_companies.extend(companies)
        app_logger.info(f"{scraper.scraper_name}: {len(companies)} companies with domains")

    app_logger.info(f"Total companies from all sources: {len(all_companies)}")

    # Deduplicate by domain
    companies_by_domain = deduplicate_by_domain(all_companies)
    app_logger.info(f"Unique companies after deduplication: {len(companies_by_domain)}")

    # Queue for enrichment
    queued_count = await queue_for_enrichment(companies_by_domain)

    app_logger.info("=" * 60)
    app_logger.info(f"Scrape complete! Queued {queued_count} companies for enrichment")
    app_logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
