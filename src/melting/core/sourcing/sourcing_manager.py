"""
Sourcing Manager - Company discovery and daily intelligence.

Handles:
- Processing discovered companies (find/create, enrich, find jobs)
- Daily intelligence report retrieval
"""

import asyncio
from datetime import date
from typing import Any, Dict, List, Set

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# Poll interval when waiting for scrapes to complete
POLL_INTERVAL_SECONDS = 10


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
        """limit: Max number of reports to return"""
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
        Process a batch of discovered companies for daily intel report .

        For each company:
        1. Deduplicate by domain
        2. Find or create in database
        3. Enrich from Apollo
        4. Discover jobs

        Returns:
            Stats dict with companies_processed and jobs_discovered
        """
        from melting.core.company import company_manager
        from melting.core.dao.intelligence_dao import intelligence_dao

        app_logger.info(f"Processing {len(companies)} discovered companies")

        # Dedupe by domain (first occurrence wins)
        unique = {c["domain"]: c for c in reversed(companies)}
        app_logger.info(f"Unique companies: {len(unique)}")

        processed = []
        companies_pending_scrape: Set[str] = set()

        for domain, data in unique.items():
            try:
                # Get or create company (includes Apollo enrichment)
                company = await company_manager.create(domain)

                # Queue job discovery (async - results arrive via webhook)
                try:
                    result = await company_manager.find_jobs(
                        user_id=None,
                        company_id=company["id"],
                    )
                    # Track companies that need scraping
                    if result.get("source") in ("queued", "in_progress"):
                        companies_pending_scrape.add(company["id"])
                except Exception as e:
                    app_logger.debug(f"Job discovery failed for {company['name']}: {e}")

                # Build sources list from input data
                sources = []
                if data.get("source"):
                    sources.append(data["source"])

                # Build company data with funding/hiring details
                company_data = {
                    "company_id": company["id"],
                    "name": company["name"],
                    "domain": domain,
                    "sources": sources,
                    "enriched": company.get("enriched_at") is not None,
                }

                # Pass through funding info if available (from startups_gallery_news)
                if data.get("funding_amount"):
                    company_data["funding_amount"] = data["funding_amount"]
                if data.get("funding_round"):
                    company_data["funding_round"] = data["funding_round"]
                if data.get("event_date"):
                    company_data["event_date"] = data["event_date"]

                processed.append(company_data)

            except ValidationException:
                app_logger.info(f"Skipping {data['name']} ({domain}): not found in Apollo")
            except Exception as e:
                app_logger.error(f"Failed to process {data['name']}: {e}")

        # Wait for all pending scrapes to complete
        if companies_pending_scrape:
            app_logger.info(
                f"Waiting for {len(companies_pending_scrape)} job scrapes to complete..."
            )
            await self._wait_for_scrapes(companies_pending_scrape)

        from melting.core.dao.jobs_dao import jobs_dao

        total_jobs = 0
        for company_data in processed:
            company_id = company_data["company_id"]
            jobs = await jobs_dao.get_active_by_company_with_tracking(company_id, user_id=None)
            jobs_count = len(jobs)
            company_data["jobs_count"] = jobs_count
            total_jobs += jobs_count

        await intelligence_dao.create_or_update_report(
            report_date=date.today(),
            companies_scraped=len(unique),
            companies_matched=len(processed),
            companies_enriched=sum(1 for c in processed if c["enriched"]),
            jobs_discovered=total_jobs,
            companies=processed,
        )

        app_logger.info(f"Processed {len(processed)} companies, {total_jobs} jobs discovered")

        return {
            "companies_processed": len(processed),
            "jobs_discovered": total_jobs,
        }

    async def _wait_for_scrapes(self, company_ids: Set[str]) -> None:
        """
        Wait for all job scrapes to complete.

        Polls job_scrape_status for each company until all are in
        a terminal state (completed or failed).

        Args:
            company_ids: Set of company UUIDs with pending scrapes
        """
        from melting.core.dao.companies_dao import companies_dao

        pending = set(company_ids)

        while pending:
            still_pending = set()

            for company_id in pending:
                company = await companies_dao.get_by_id(company_id)
                status = company.job_scrape_status if company else None

                # Check if still in progress
                if status in ("queued", "processing"):
                    still_pending.add(company_id)

            if still_pending:
                app_logger.info(
                    f"Still waiting for {len(still_pending)} scrapes to complete..."
                )
                await asyncio.sleep(POLL_INTERVAL_SECONDS)

            pending = still_pending

        app_logger.info("All job scrapes completed")



# Singleton instance
sourcing_manager = SourcingManager()


def get_sourcing_manager() -> SourcingManager:
    """Get the sourcing manager singleton."""
    return sourcing_manager
