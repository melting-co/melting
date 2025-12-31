"""
Company Sourcing Tasks

Orchestrates company discovery from external sources:
- Scrapes startups.gallery for new companies via scraper microservice (calls scraper_client)
- Calls SourcingManager to process discovered companies

Called by scheduler daily at 6:00 AM.
"""

from typing import Any, Dict

from melting.connectors.scraper_client import scraper_client
from melting.core.dao.scraping_dao import scraping_dao
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger


async def run_daily_sourcing() -> Dict[str, Any]:
    """
    Run the full daily company sourcing pipeline.

    1. Get cutoff time from scraping_dao
    2. Scrape companies from startups.gallery via scraper service
    3. Process via SourcingManager (dedupe, enrich, find jobs)
    4. Update last run time in scraping_dao

    Called by scheduler at 6:00 AM daily. (UTC)

    Returns:
        Stats dict with companies_processed and jobs_discovered
    """
    from melting.core.sourcing import sourcing_manager

    app_logger.info("=" * 60)
    app_logger.info("Daily Company Sourcing Pipeline")
    app_logger.info("=" * 60)

    # Step 1: Get cutoff time from DAO
    cutoff_time = await scraping_dao.get_cutoff_time(
        "startups_gallery",
        default_hours_ago=24
    )
    app_logger.info(f"Using cutoff time: {cutoff_time}")

    # Step 2: Scrape from startups.gallery via scraper microservice
    try:
        companies = await scraper_client.scrape_gallery(cutoff_time)
    except Exception as e:
        app_logger.error(f"Scraper failed: {e}")
        raise SystemOperationException("Daily sourcing scraper failed", e)

    app_logger.info(f"Scraped {len(companies)} companies")

    # Step 3: Process discovered companies via SourcingManager
    result = await sourcing_manager.process_discovered_companies(companies)

    # Step 4: Update last run time - ONLY if items were found
    if len(companies) > 0:
        await scraping_dao.update_last_run(
            "startups_gallery",
            items_processed=len(companies),
            items_queued=result["companies_processed"]
        )
        app_logger.info("Updated scraper state with new cutoff time")
    else:
        app_logger.warning(
            "No items found - NOT advancing cutoff time to avoid missing future items"
        )

    app_logger.info("=" * 60)
    app_logger.info(
        f"Complete! {result['companies_processed']} companies, "
        f"{result['jobs_discovered']} jobs"
    )
    app_logger.info("=" * 60)

    return result
