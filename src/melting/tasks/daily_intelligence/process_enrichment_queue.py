"""
Process Enrichment Queue - Enriches companies and discovers jobs

Processes items from the enrichment_queue:
1. Create or match company in database
2. Enrich company via Apollo (if not already enriched)
3. Discover jobs via job board scrapers
4. Update daily intelligence report

Usage:
    python -m melting.tasks.daily_intelligence.process_enrichment_queue
"""

import asyncio
from datetime import date
from typing import Any, Dict, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.daily_intelligence_dao import daily_intelligence_dao
from melting.core.dao.enrichment_queue_dao import enrichment_queue_dao
from melting.core.infrastructure.logging import app_logger

# Job discovery imports - these scrapers discover jobs from company career pages
from melting.core.jobs.job_manager import job_manager


async def find_or_create_company(
    company_name: str,
    company_domain: str,
    source_data: Dict[str, Any]
) -> tuple[Optional[str], bool]:
    """
    Find existing company by domain or create new one.

    Args:
        company_name: Name of the company
        company_domain: Domain of the company
        source_data: Metadata from scraping (may include apollo_id)

    Returns:
        Tuple of (Company ID or None if creation failed, is_new flag)
    """
    # Check if company exists by domain
    existing = await companies_dao.get_by_domain(company_domain)

    if existing:
        app_logger.debug(f"Found existing company: {company_name} ({existing.id})")
        return existing.id, False

    # Create new company
    apollo_id = source_data.get('apollo_id')

    company = await companies_dao.create({
        'name': company_name,
        'domain': company_domain,
        'apollo_organization_id': apollo_id,
    })

    app_logger.info(f"Created new company: {company_name} ({company.id})")
    return company.id, True


async def enrich_company_if_needed(company_id: str) -> bool:
    """
    Enrich company via Apollo if not already enriched.

    Uses company_manager._enrich_from_apollo() which handles all field mapping.

    Args:
        company_id: ID of the company to enrich

    Returns:
        True if enrichment succeeded or already enriched
    """
    from melting.core.companies.company_manager import company_manager

    # Check if already enriched
    company = await companies_dao.get_by_id(company_id)

    if company.enriched_at:
        app_logger.debug(f"Company already enriched: {company.name}")
        return True

    # Enrich via Apollo using existing company_manager method
    try:
        await company_manager._enrich_from_apollo(company_id)
        return True
    except Exception as e:
        app_logger.warning(f"Enrichment failed for company {company_id}: {e}")
        return False


async def discover_jobs(company_id: str) -> int:
    """
    Discover jobs for a company using existing job scrapers.

    Args:
        company_id: ID of the company

    Returns:
        Number of jobs discovered
    """
    from melting.core.exceptions import SystemOperationException, ValidationException

    try:
        result = await job_manager.find_jobs_for_company(company_id)

        jobs_found = result['scrape_info']['total_jobs_found']

        if jobs_found > 0:
            app_logger.info(f"Discovered {jobs_found} jobs for company {company_id}")

        return jobs_found

    except ValidationException as e:
        # No supported job board platform - not an error, just no jobs to scrape
        app_logger.debug(f"No supported job platform for company {company_id}: {e}")
        return 0

    except SystemOperationException as e:
        app_logger.warning(f"Job discovery failed for company {company_id}: {e}")
        return 0


async def process_queue_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process a single enrichment queue item.

    Args:
        item: Queue item from enrichment_queue

    Returns:
        Result dict with status and metrics
    """
    item_id = str(item['id'])
    company_name = item['company_name']
    company_domain = item['company_domain']
    source_data = item['source_data'] or {}

    app_logger.info(f"Processing: {company_name} ({company_domain})")

    # Mark as processing
    await enrichment_queue_dao.mark_processing(item_id)

    try:
        # Step 1: Find or create company
        company_id, is_new = await find_or_create_company(
            company_name, company_domain, source_data
        )

        if not company_id:
            await enrichment_queue_dao.mark_failed(item_id, "Failed to create company")
            return {'status': 'failed', 'reason': 'company_creation_failed'}

        # Step 2: Enrich company
        enriched = await enrich_company_if_needed(company_id)

        # Step 3: Discover jobs
        jobs_found = await discover_jobs(company_id)

        await enrichment_queue_dao.mark_completed(
            item_id=item_id,
            company_id=company_id,
            jobs_found=jobs_found
        )

        return {
            'status': 'completed',
            'company_id': company_id,
            'enriched': enriched,
            'jobs_found': jobs_found,
            'is_new': is_new,
        }

    except Exception as e:
        app_logger.error(f"Failed to process {company_name}: {e}", exc_info=True)
        await enrichment_queue_dao.mark_failed(item_id, "Processing failed")
        return {'status': 'failed', 'reason': 'processing_failed'}


async def update_daily_report(
    report_date: date,
    companies_processed: int,
    companies_enriched: int,
    jobs_discovered: int
) -> None:
    """
    Update daily intelligence report with processing results.

    Args:
        report_date: Date of the report
        companies_processed: Number of companies processed
        companies_enriched: Number of companies enriched
        jobs_discovered: Total jobs discovered
    """
    await daily_intelligence_dao.increment_stats(
        report_date=report_date,
        companies_enriched_delta=companies_enriched,
        jobs_discovered_delta=jobs_discovered,
    )


async def main(batch_size: int = 10):
    """
    Process pending items from enrichment queue.

    Args:
        batch_size: Number of items to process per batch
    """
    app_logger.info("=" * 60)
    app_logger.info("Daily Intelligence Pipeline - Process Enrichment Queue")
    app_logger.info("=" * 60)

    today = date.today()

    # Track metrics
    total_processed = 0
    total_enriched = 0
    total_jobs = 0
    processed_companies = []  # Track company details for report

    while True:
        items = await enrichment_queue_dao.get_pending(limit=batch_size)

        if not items:
            app_logger.info("No more pending items in queue")
            break

        app_logger.info(f"Processing batch of {len(items)} items")

        for item in items:
            result = await process_queue_item(item)

            total_processed += 1

            if result['status'] == 'completed':
                if result['enriched']:
                    total_enriched += 1
                total_jobs += result['jobs_found']

                # Track company for report
                processed_companies.append({
                    'company_id': result['company_id'],
                    'name': item['company_name'],
                    'domain': item['company_domain'],
                    'sources': item['sources'] or [],
                    'is_new': result['is_new'],
                    'jobs_count': result['jobs_found'],
                })

            # Rate limiting between items (conservative for Apollo)
            await asyncio.sleep(2.0)

    await daily_intelligence_dao.create_or_update_report(
        report_date=today,
        companies_scraped=total_processed,
        companies_matched=total_processed,  # All queued items were matched
        companies_enriched=total_enriched,
        jobs_discovered=total_jobs,
        companies=processed_companies,
    )

    app_logger.info("=" * 60)
    app_logger.info("Queue processing complete!")
    app_logger.info(f"  Processed: {total_processed}")
    app_logger.info(f"  Enriched: {total_enriched}")
    app_logger.info(f"  Jobs discovered: {total_jobs}")
    app_logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
