"""
Career Page Scraping Tasks

Orchestrates career page scraping:
- Batch processing for scheduled task (nightly)
- Admin listing methods for queue visibility

Single company scraping logic is in CompanyManager.scrape_company_careers().
"""

from typing import Any, Dict, List

from melting.core.infrastructure.logging import app_logger

# =============================================================================
# ADMIN LISTING METHODS
# =============================================================================


async def get_pending_career_scrapes() -> List[Dict[str, Any]]:
    """
    Get companies pending career page scrape.

    Used by admin dashboard to see scrape queue.

    Returns:
        List of company dicts with scrape status fields
    """
    from melting.core.dao.companies_dao import companies_dao

    return await companies_dao.get_by_job_scrape_status("pending")


async def get_failed_career_scrapes() -> List[Dict[str, Any]]:
    """
    Get companies that failed career page scraping.

    Used by admin dashboard for manual review.

    Returns:
        List of company dicts with error info
    """
    from melting.core.dao.companies_dao import companies_dao

    return await companies_dao.get_by_job_scrape_status("failed")


async def get_no_jobs_career_scrapes() -> List[Dict[str, Any]]:
    """
    Get companies where scrape succeeded but found 0 jobs.

    These may need manual review (broken scraper, wrong career page, etc.)

    Returns:
        List of company dicts
    """
    from melting.core.dao.companies_dao import companies_dao

    return await companies_dao.get_by_job_scrape_status("complete_no_jobs")


# =============================================================================
# BATCH PROCESSING (Scheduled Task)
# =============================================================================


async def process_pending_career_scrapes() -> Dict[str, Any]:
    """
    Process all pending companies for career page scraping.

    Queries companies with job_scrape_status='pending' and scrapes their
    career pages using the batch scraper (shares one browser for efficiency).

    Called by scheduler at 2:00 AM nightly.

    Returns:
        Stats dict with success/failed counts and total jobs found
    """
    from melting.core.company import company_manager
    from melting.core.dao.companies_dao import companies_dao
    from melting.scrapers.career_page import career_page_scraper

    app_logger.info("=" * 60)
    app_logger.info("Career Page Scrape - Starting")
    app_logger.info("=" * 60)

    pending = await companies_dao.get_by_job_scrape_status("pending")

    if not pending:
        app_logger.info("No pending companies for career scrape")
        return {"success": 0, "failed": 0, "total_jobs": 0}

    app_logger.info(f"Processing {len(pending)} pending companies")

    stats = {"success": 0, "failed": 0, "total_jobs": 0}

    # Mark all as processing before starting batch
    for company in pending:
        await companies_dao.update(company["id"], {"job_scrape_status": "processing"})

    # Use batch scraper - shares one browser across all companies for efficiency
    # scrape_batch yields Tuple[company_dict, Union[CareerScrapeResult, Exception]]
    from melting.scrapers.career_page.models import CareerScrapeResult

    async for company, result_or_error in career_page_scraper.scrape_batch(pending):
        company_id = company["id"]
        company_name = company["name"]

        # Check for success type - scraper yields either CareerScrapeResult or Exception
        if type(result_or_error) is CareerScrapeResult:
            processing_result = await company_manager._process_career_scrape_result(
                company_id=company_id,
                company_name=company_name,
                result=result_or_error,
            )
            stats["success"] += 1
            stats["total_jobs"] += processing_result["jobs_found"]
        else:
            # Scraper yielded an exception
            stats["failed"] += 1
            await company_manager._handle_career_scrape_failure(
                company_id, company_name, result_or_error
            )

    app_logger.info("=" * 60)
    app_logger.info(
        f"Career scrape complete: {stats['success']} success, "
        f"{stats['failed']} failed, {stats['total_jobs']} jobs"
    )
    app_logger.info("=" * 60)

    return stats
