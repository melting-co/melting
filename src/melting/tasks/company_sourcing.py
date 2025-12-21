"""
Company Sourcing Tasks

Orchestrates company discovery from external sources:
- Scrapes startups.gallery for new companies
- Calls SourcingManager to process discovered companies

Called by scheduler daily at 6:00 AM.
"""

from typing import Any, Dict

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger


async def run_daily_sourcing() -> Dict[str, Any]:
    """
    Run the full daily company sourcing pipeline.

    1. Scrape companies from startups.gallery (last 24h)
    2. Process via SourcingManager (dedupe, enrich, find jobs)

    Called by scheduler at 6:00 AM daily.

    Returns:
        Stats dict with companies_processed and jobs_discovered
    """
    from melting.core.sourcing import sourcing_manager
    from melting.scrapers.startups_gallery.scraper import StartupsGalleryScraper

    app_logger.info("=" * 60)
    app_logger.info("Daily Company Sourcing Pipeline")
    app_logger.info("=" * 60)

    # Step 1: Scrape from startups.gallery
    try:
        companies = await StartupsGalleryScraper().run_incremental_scrape()
    except Exception as e:
        app_logger.error(f"Scraper failed: {e}")
        raise SystemOperationException("Daily sourcing scraper failed", e)

    app_logger.info(f"Scraped {len(companies)} companies")

    # Step 2: Process discovered companies via SourcingManager
    result = await sourcing_manager.process_discovered_companies(companies)

    app_logger.info("=" * 60)
    app_logger.info(
        f"Complete! {result['companies_processed']} companies, "
        f"{result['jobs_discovered']} jobs"
    )
    app_logger.info("=" * 60)

    return result
