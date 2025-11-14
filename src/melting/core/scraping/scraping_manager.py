"""
Scraping Manager - Orchestrates job board scraping workflows.

This manager coordinates scraping operations across different job board platforms
(Greenhouse, Lever, Ashby, etc.) and handles business logic around:
- Job deduplication
- Pagination orchestration
- Error recovery
- Data transformation
"""
from typing import Dict, List, Optional
from datetime import datetime
from dateutil import parser as date_parser

from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException, SystemOperationException
from melting.core.dao import companies_dao, jobs_dao
from melting.connectors.greenhouse.greenhouse_client import greenhouse_client


class ScrapingManager:
    """Orchestrates job scraping workflows"""

    async def scrape_company_greenhouse_jobs(
        self,
        company_id: str,
        force_rescrape: bool = False
    ) -> Dict:
        """
        Scrape all jobs from a company's Greenhouse job board.

        Args:
            company_id: Company ID to scrape
            force_rescrape: If True, re-scrape all jobs even if unchanged

        Returns:
            Dict with scraping results:
                - company_name: Company name
                - total_jobs_found: Total jobs on Greenhouse
                - new_jobs: Number of new jobs added
                - updated_jobs: Number of existing jobs updated
                - unchanged_jobs: Number of jobs already up-to-date
                - errors: List of errors encountered

        Raises:
            ValidationException: If company not found or has no Greenhouse URL
            SystemOperationException: On scraping failures
        """
        # 1. Get company and validate
        company = await companies_dao.get_by_id(company_id)

        if not company:
            raise ValidationException(f"Company not found: {company_id}")

        job_board_urls = company.job_board_urls or {}
        greenhouse_url = job_board_urls.get('greenhouse')

        if not greenhouse_url:
            raise ValidationException(
                f"Company '{company.name}' does not have a Greenhouse URL configured"
            )

        app_logger.info(f"Starting Greenhouse scrape for {company.name}: {greenhouse_url}")

        # 2. Fetch first page to get total pages
        try:
            first_page = await greenhouse_client.fetch_jobs(greenhouse_url, page=1)
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from Greenhouse",
                e
            )

        total_pages = first_page['total_pages']
        total_jobs_found = first_page['total_jobs']

        # 3. Process first page jobs
        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for job_data in first_page['jobs']:
            try:
                result = await self._upsert_job(
                    company_id=company_id,
                    job_data=job_data,
                    source='greenhouse',
                    force_update=force_rescrape
                )

                if result == 'new':
                    new_jobs += 1
                elif result == 'updated':
                    updated_jobs += 1
                elif result == 'unchanged':
                    unchanged_jobs += 1

            except Exception as e:
                error_msg = f"Failed to process job {job_data.get('title', 'Unknown')}: {str(e)}"
                app_logger.error(error_msg)
                errors.append(error_msg)

        # 4. Fetch and process remaining pages
        for page_num in range(2, total_pages + 1):
            try:
                page_data = await greenhouse_client.fetch_jobs(greenhouse_url, page=page_num)

                for job_data in page_data['jobs']:
                    try:
                        result = await self._upsert_job(
                            company_id=company_id,
                            job_data=job_data,
                            source='greenhouse',
                            force_update=force_rescrape
                        )

                        if result == 'new':
                            new_jobs += 1
                        elif result == 'updated':
                            updated_jobs += 1
                        elif result == 'unchanged':
                            unchanged_jobs += 1

                    except Exception as e:
                        error_msg = f"Failed to process job {job_data.get('title', 'Unknown')}: {str(e)}"
                        app_logger.error(error_msg)
                        errors.append(error_msg)

            except Exception as e:
                error_msg = f"Failed to fetch page {page_num}: {str(e)}"
                app_logger.error(error_msg)
                errors.append(error_msg)
                # Continue to next page instead of failing completely

        # 5. Log summary
        app_logger.info(
            f"Greenhouse scrape complete for {company.name}: "
            f"{new_jobs} new, {updated_jobs} updated, {unchanged_jobs} unchanged, "
            f"{len(errors)} errors"
        )

        return {
            'company_name': company.name,
            'total_jobs_found': total_jobs_found,
            'new_jobs': new_jobs,
            'updated_jobs': updated_jobs,
            'unchanged_jobs': unchanged_jobs,
            'errors': errors
        }

    async def _upsert_job(
        self,
        company_id: str,
        job_data: Dict,
        source: str,
        force_update: bool = False
    ) -> str:
        """
        Insert or update a job with deduplication.

        Args:
            company_id: Company ID
            job_data: Raw job data from source
            source: Job source ('greenhouse', 'lever', etc.)
            force_update: If True, always update even if unchanged

        Returns:
            'new', 'updated', or 'unchanged'
        """
        # Extract external ID
        external_id = str(job_data['id'])

        # Parse posted_date if it's a string
        posted_date = job_data.get('published_at')
        if posted_date and isinstance(posted_date, str):
            try:
                posted_date = date_parser.parse(posted_date)
            except Exception:
                posted_date = None  # If parsing fails, set to None

        # Transform to our schema
        job_obj = {
            'company_id': company_id,
            'title': job_data['title'],
            'location': job_data.get('location', 'Unknown'),
            'application_url': job_data['absolute_url'],
            'external_id': external_id,
            'scraper_source': source,
            'description': job_data.get('content', ''),
            'posted_date': posted_date,
            'raw_data': job_data  # Store full JSON including department info
        }

        # Check if job already exists by external_id + source
        existing_job = await jobs_dao.get_by_external_id(external_id, source)

        if existing_job:
            # Job exists - check if update needed
            if force_update or self._job_needs_update(existing_job, job_obj):
                # Update the job (reuse application_url for uniqueness)
                job_obj['application_url'] = existing_job.application_url
                await jobs_dao.update(existing_job.id, job_obj)
                return 'updated'
            else:
                # Just update scraped_at timestamp
                await jobs_dao.update(existing_job.id, {'scraped_at': datetime.utcnow()})
                return 'unchanged'
        else:
            # New job - create it
            await jobs_dao.create(job_obj)
            return 'new'

    def _job_needs_update(self, existing: object, new: Dict) -> bool:
        """
        Determine if a job needs to be updated.

        Compare key fields to detect changes.
        """
        fields_to_compare = ['title', 'location', 'description']

        for field in fields_to_compare:
            existing_value = getattr(existing, field, None)
            new_value = new.get(field)
            if existing_value != new_value:
                return True

        return False


# Singleton instance
scraping_manager = ScrapingManager()
