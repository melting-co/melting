"""
Sourcing Manager - Company discovery and daily intelligence.

Handles:
- Processing discovered companies (find/create, enrich, find jobs)
- Daily intelligence report retrieval
"""

from datetime import date
from typing import Any, Dict, List, Tuple

from melting.core.infrastructure.logging import app_logger


def _domains_match(domain1: str, domain2: str) -> Tuple[bool, str]:
    """
    Check if two domains match (exact or fuzzy).

    Returns:
        (match: bool, match_type: 'exact', 'fuzzy', or 'none')
    """
    d1 = domain1.replace("www.", "").lower()
    d2 = domain2.replace("www.", "").lower()

    if d1 == d2:
        return (True, "exact")

    root1 = d1.split(".")[0]
    root2 = d2.split(".")[0]

    if root1 == root2 and root1:
        return (True, "fuzzy")

    return (False, "none")


class SourcingManager:
    """
    Manages company discovery and daily intelligence.

    Responsibilities:
    - Process discovered companies (find/create, enrich, discover jobs)
    - Retrieve daily intelligence reports
    """

    # =========================================================================
    # REPORTS
    # =========================================================================

    async def get_reports(self, limit: int) -> Dict[str, Any]:
        """
        Get daily intelligence reports.

        Args:
            limit: Max number of reports to return

        Returns:
            Dict with reports list and total_count
        """
        from melting.core.dao.intelligence_dao import intelligence_dao

        total_count = await intelligence_dao.count_reports()
        actual_limit = min(limit, total_count)
        reports = await intelligence_dao.get_reports(limit=actual_limit)

        return {
            "reports": reports,
            "total_count": total_count,
        }

    # =========================================================================
    # COMPANY DISCOVERY
    # =========================================================================

    async def process_discovered_companies(
        self, companies: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Process a batch of discovered companies.

        For each company:
        1. Deduplicate by domain
        2. Find or create in database
        3. Enrich from Apollo
        4. Discover jobs

        Updates the daily intelligence report.

        Args:
            companies: List of company dicts with 'name' and 'domain' keys

        Returns:
            Stats dict with companies_processed and jobs_discovered
        """
        from melting.core.company import company_manager
        from melting.core.dao.intelligence_dao import intelligence_dao

        app_logger.info(f"Processing {len(companies)} discovered companies")

        # Dedupe by domain (first occurrence wins)
        unique = {c["domain"]: c for c in reversed(companies)}
        app_logger.info(f"Unique companies: {len(unique)}")

        # Process each company
        processed = []
        total_jobs = 0

        for domain, data in unique.items():
            try:
                # Find or create company
                company, is_new = await self._find_or_create_company(data)

                # Enrich via get_intel (handles caching internally)
                enriched = False
                if not company.enriched_at:
                    try:
                        await company_manager.get_intel(
                            user_id=None,
                            company_id=company.id,
                        )
                        enriched = True
                    except Exception as e:
                        app_logger.warning(f"Enrichment failed for {company.name}: {e}")

                # Find jobs - use CompanyManager's job discovery
                jobs_found = 0
                try:
                    # Get jobs triggers discovery if needed
                    # We pass None for user_id since this is a background task with no user context
                    result = await company_manager.get_jobs(
                        user_id=None,
                        company_id=company.id,
                        refresh=True,
                    )
                    jobs_found = result["count"]
                except Exception as e:
                    app_logger.debug(f"No jobs for {company.name}: {e}")

                total_jobs += jobs_found

                # Build sources list from input data
                sources = []
                if data.get("source"):
                    sources.append(data["source"])

                processed.append(
                    {
                        "company_id": company.id,
                        "name": company.name,
                        "domain": domain,
                        "sources": sources,
                        "is_new": is_new,
                        "enriched": enriched or company.enriched_at is not None,
                        "jobs_count": jobs_found,
                    }
                )

            except Exception as e:
                app_logger.error(f"Failed to process {data['name']}: {e}")

        # Update daily report
        await intelligence_dao.create_or_update_report(
            report_date=date.today(),
            companies_scraped=len(unique),
            companies_matched=len(processed),
            companies_enriched=sum(1 for c in processed if c["enriched"]),
            jobs_discovered=total_jobs,
            companies=processed,
        )

        app_logger.info(f"Processed {len(processed)} companies, {total_jobs} jobs")

        return {
            "companies_processed": len(processed),
            "jobs_discovered": total_jobs,
        }

    async def _find_or_create_company(
        self, data: Dict[str, Any]
    ) -> Tuple[Any, bool]:
        """
        Find existing company by domain or create new one.

        Returns:
            Tuple of (company, is_new)
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao.companies_dao import companies_dao

        name = data["name"]
        domain = data["domain"]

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
                is_match, _ = _domains_match(domain, result["domain"])
                if is_match:
                    apollo_org_id = result["apollo_id"]
                    break
        except Exception as e:
            app_logger.warning(f"Apollo search failed for {name}: {e}")

        # Create company
        company = await companies_dao.create(
            {
                "name": name,
                "domain": domain,
                "apollo_organization_id": apollo_org_id,
            }
        )
        app_logger.info(f"Created: {name}")

        return company, True


# Singleton instance
sourcing_manager = SourcingManager()


def get_sourcing_manager() -> SourcingManager:
    """Get the sourcing manager singleton."""
    return sourcing_manager
