"""
Intelligence Manager - Daily intelligence pipeline.

Simple flow:
1. Scrape companies (last 24h)
2. Deduplicate by domain
3. For each company: find/create -> enrich -> find jobs
4. Update daily report
"""

from datetime import date
from typing import Any, Dict, Tuple

from melting.connectors.apollo_client import apollo_client
from melting.core.companies.company_manager import company_manager
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.daily_intelligence_dao import daily_intelligence_dao
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.core.jobs.job_manager import job_manager
from melting.scrapers.startups_gallery.scraper import StartupsGalleryScraper


def _domains_match(domain1: str, domain2: str) -> Tuple[bool, str]:
    """
    Check if two domains match (exact or fuzzy).

    Returns:
        (match: bool, match_type: 'exact', 'fuzzy', or 'none')
    """
    d1 = domain1.replace('www.', '').lower()
    d2 = domain2.replace('www.', '').lower()

    if d1 == d2:
        return (True, 'exact')

    root1 = d1.split('.')[0]
    root2 = d2.split('.')[0]

    if root1 == root2 and root1:
        return (True, 'fuzzy')

    return (False, 'none')


class IntelligenceManager:
    """Daily intelligence pipeline."""

    async def run_daily_intelligence(self) -> Dict[str, Any]:
        """
        Run the full daily intelligence pipeline.

        Called by scheduler. Single pass through all companies.
        """
        app_logger.info("=" * 60)
        app_logger.info("Daily Intelligence Pipeline")
        app_logger.info("=" * 60)

        # Scrape
        try:
            companies = await StartupsGalleryScraper().run_incremental_scrape()
        except Exception as e:
            app_logger.error(f"Scraper failed: {e}")
            raise SystemOperationException("Daily intelligence scraper failed", e)

        app_logger.info(f"Scraped {len(companies)} companies")

        # Dedupe by domain (first occurrence wins)
        unique = {c['domain']: c for c in reversed(companies)}
        app_logger.info(f"Unique companies: {len(unique)}")

        # Process each company
        processed = []
        total_jobs = 0

        for domain, data in unique.items():
            try:
                # Find or create company
                company, is_new = await self._find_or_create_company(data)

                # Enrich
                enriched = False
                if not company.enriched_at:
                    try:
                        await company_manager.enrich_from_apollo(company.id)
                        enriched = True
                    except Exception as e:
                        app_logger.warning(f"Enrichment failed for {company.name}: {e}")

                # Find jobs
                jobs_found = 0
                try:
                    result = await job_manager.find_jobs_for_company(company.id)
                    jobs_found = result['scrape_info']['total_jobs_found']
                except Exception as e:
                    app_logger.debug(f"No jobs for {company.name}: {e}")

                total_jobs += jobs_found
                processed.append({
                    'company_id': company.id,
                    'name': company.name,
                    'domain': domain,
                    'is_new': is_new,
                    'enriched': enriched or company.enriched_at is not None,
                    'jobs_count': jobs_found,
                })

            except Exception as e:
                app_logger.error(f"Failed to process {data['name']}: {e}")

        # Update daily report
        await daily_intelligence_dao.create_or_update_report(
            report_date=date.today(),
            companies_scraped=len(unique),
            companies_matched=len(processed),
            companies_enriched=sum(1 for c in processed if c['enriched']),
            jobs_discovered=total_jobs,
            companies=processed,
        )

        app_logger.info("=" * 60)
        app_logger.info(f"Complete! {len(processed)} companies, {total_jobs} jobs")
        app_logger.info("=" * 60)

        return {
            "companies_processed": len(processed),
            "jobs_discovered": total_jobs,
        }

    async def _find_or_create_company(self, data: Dict[str, Any]) -> Tuple[Any, bool]:
        """
        Find existing company by domain or create new one.

        Returns:
            Tuple of (company, is_new)
        """
        name = data['name']
        domain = data['domain']

        # Check cache
        existing = await companies_dao.get_by_domain(domain)
        if existing:
            app_logger.debug(f"Cache hit: {name}")
            return existing, False

        # Search Apollo for org ID
        apollo_org_id = None
        try:
            results = await apollo_client.search_organizations(query=name, limit=5)
            for result in results:
                is_match, _ = _domains_match(domain, result['domain'])
                if is_match:
                    apollo_org_id = result['apollo_id']
                    break
        except Exception as e:
            app_logger.warning(f"Apollo search failed for {name}: {e}")

        # Create company
        company = await companies_dao.create({
            'name': name,
            'domain': domain,
            'apollo_organization_id': apollo_org_id,
        })
        app_logger.info(f"Created: {name}")

        return company, True

    # ============================================
    # PASS THROUGH METHOD FOR UI
    # ============================================

    async def get_reports(self, limit: int) -> Dict[str, Any]:
        """
        Get daily intelligence reports.

        Args:
            limit: Max number of reports to return

        Returns:
            Dict with reports list and total_count
        """
        total_count = await daily_intelligence_dao.count_reports()
        actual_limit = min(limit, total_count)
        reports = await daily_intelligence_dao.get_reports(limit=actual_limit)

        return {
            "reports": reports,
            "total_count": total_count,
        }


# Singleton instance
intelligence_manager = IntelligenceManager()
