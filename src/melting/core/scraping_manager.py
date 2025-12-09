"""
Scraping Manager - Orchestrates job board scraping workflows.

This manager coordinates scraping operations across different job board platforms
(Greenhouse, Lever, Ashby, etc.) and handles business logic around:
- Job deduplication
- Pagination orchestration
- Error recovery
- Data transformation
"""
from datetime import datetime, timezone
from typing import Dict, Optional

import httpx
from dateutil import parser as date_parser

from melting.connectors.ashby_client import ashby_client
from melting.connectors.greenhouse_client import greenhouse_client
from melting.connectors.lever_client import lever_client
from melting.connectors.openai_client import openai_client
from melting.core.infrastructure.logging import app_logger
from melting.core.dao import companies_dao, jobs_dao
from melting.core.exceptions import SystemOperationException, ValidationException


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
            raise ValidationException(
                f"Company not found with ID '{company_id}'. "
                f"Please verify the company exists in the database."
            )

        job_board_urls = company.job_board_urls or {}
        greenhouse_url = job_board_urls.get('greenhouse')

        if not greenhouse_url:
            raise ValidationException(
                f"Company '{company.name}' (ID: {company_id}) does not have a Greenhouse URL configured. "
                f"Please add a Greenhouse URL to the company record or use a different scraping method."
            )

        app_logger.info(f"Starting Greenhouse scrape for {company.name}: {greenhouse_url}")

        # 2. Fetch first page to get total pages
        try:
            first_page = await greenhouse_client.fetch_jobs(greenhouse_url, page=1)
        except ValidationException:
            # Re-raise validation errors (like 404) - these are user errors, not system errors
            raise
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from Greenhouse for company '{company.name}' "
                f"at {greenhouse_url} (page 1)",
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

            except ValidationException as e:
                # Expected: Malformed job data - log and skip this specific job
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter - external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue  # OK to continue for this specific job

            except SystemOperationException as e:
                # Critical: Database/network failure - fail fast
                app_logger.error(f"Critical error processing job: {e}")
                raise  # Re-raise to fail the entire scrape

            except Exception as e:
                # Unknown error - treat as critical
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter - external scraper data
                    e
                )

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

                    except ValidationException as e:
                        # Expected: Malformed job data - log and skip this specific job
                        error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter - external scraper data
                        app_logger.warning(error_msg)
                        errors.append(error_msg)
                        continue  # OK to continue for this specific job

                    except SystemOperationException as e:
                        # Critical: Database/network failure - fail fast
                        app_logger.error(f"Critical error processing job: {e}")
                        raise  # Re-raise to fail the entire scrape

                    except Exception as e:
                        # Unknown error - treat as critical
                        raise SystemOperationException(
                            f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter - external scraper data
                            e
                        )

            except ValidationException:
                # Page fetch validation error (e.g., 404) - re-raise
                raise

            except SystemOperationException:
                # Page fetch system error - re-raise
                raise

            except Exception as e:
                # Unexpected error fetching page - convert and re-raise
                raise SystemOperationException(
                    f"Failed to fetch page {page_num} from Greenhouse for company '{company.name}' "
                    f"at {greenhouse_url}",
                    e
                )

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

    async def scrape_company_ashby_jobs(
        self,
        company_id: str,
        force_rescrape: bool = False
    ) -> Dict:
        """
        Scrape all jobs from a company's Ashby job board.

        Note: Ashby returns all jobs in a single request (no pagination).

        Args:
            company_id: Company ID to scrape
            force_rescrape: If True, re-scrape all jobs even if unchanged

        Returns:
            Dict with scraping results:
                - company_name: Company name
                - total_jobs_found: Total jobs on Ashby
                - new_jobs: Number of new jobs added
                - updated_jobs: Number of existing jobs updated
                - unchanged_jobs: Number of jobs already up-to-date
                - errors: List of errors encountered

        Raises:
            ValidationException: If company not found or has no Ashby URL
            SystemOperationException: On scraping failures
        """
        # 1. Get company and validate
        company = await companies_dao.get_by_id(company_id)

        if not company:
            raise ValidationException(
                f"Company not found with ID '{company_id}'. "
                f"Please verify the company exists in the database."
            )

        job_board_urls = company.job_board_urls or {}
        ashby_url = job_board_urls.get('ashby')

        if not ashby_url:
            raise ValidationException(
                f"Company '{company.name}' (ID: {company_id}) does not have an Ashby URL configured. "
                f"Please add an Ashby URL to the company record or use a different scraping method."
            )

        app_logger.info(f"Starting Ashby scrape for {company.name}: {ashby_url}")

        # 2. Fetch all jobs (Ashby returns everything in one request)
        try:
            result = await ashby_client.fetch_jobs(ashby_url, page=1)
        except ValidationException:
            # Re-raise validation errors (like 404) - these are user errors, not system errors
            raise
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from Ashby for company '{company.name}' "
                f"at {ashby_url}",
                e
            )

        total_jobs_found = result['total_jobs']
        company_slug = result['company_slug']

        # 3. Process all jobs
        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for job_data in result['jobs']:
            try:
                # Add company_slug to job_data for URL construction
                job_data['company_slug'] = company_slug

                result_status = await self._upsert_job(
                    company_id=company_id,
                    job_data=job_data,
                    source='ashby',
                    force_update=force_rescrape
                )

                if result_status == 'new':
                    new_jobs += 1
                elif result_status == 'updated':
                    updated_jobs += 1
                elif result_status == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                # Expected: Malformed job data - log and skip this specific job
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter - external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue  # OK to continue for this specific job

            except SystemOperationException as e:
                # Critical: Database/network failure - fail fast
                app_logger.error(f"Critical error processing job: {e}")
                raise  # Re-raise to fail the entire scrape

            except Exception as e:
                # Unknown error - treat as critical
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter - external scraper data
                    e
                )

        # 4. Log summary
        app_logger.info(
            f"Ashby scrape complete for {company.name}: "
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

    async def scrape_company_lever_jobs(
        self,
        company_id: str,
        force_rescrape: bool = False
    ) -> Dict:
        """
        Scrape all jobs from a company's Lever job board.

        Note: Lever returns all jobs in a single request (no pagination).

        Args:
            company_id: Company ID to scrape
            force_rescrape: If True, re-scrape all jobs even if unchanged

        Returns:
            Dict with scraping results:
                - company_name: Company name
                - total_jobs_found: Total jobs on Lever
                - new_jobs: Number of new jobs added
                - updated_jobs: Number of existing jobs updated
                - unchanged_jobs: Number of jobs already up-to-date
                - errors: List of errors encountered

        Raises:
            ValidationException: If company not found or has no Lever URL
            SystemOperationException: On scraping failures
        """
        # 1. Get company and validate
        company = await companies_dao.get_by_id(company_id)

        if not company:
            raise ValidationException(
                f"Company not found with ID '{company_id}'. "
                f"Please verify the company exists in the database."
            )

        job_board_urls = company.job_board_urls or {}
        lever_url = job_board_urls.get('lever')

        if not lever_url:
            raise ValidationException(
                f"Company '{company.name}' (ID: {company_id}) does not have a Lever URL configured. "
                f"Please add a Lever URL to the company record or use a different scraping method."
            )

        app_logger.info(f"Starting Lever scrape for {company.name}: {lever_url}")

        # 2. Fetch all jobs (Lever returns everything in one request)
        try:
            result = await lever_client.fetch_jobs(lever_url, page=1)
        except ValidationException:
            # Re-raise validation errors (like 404) - these are user errors, not system errors
            raise
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from Lever for company '{company.name}' "
                f"at {lever_url}",
                e
            )

        total_jobs_found = result['total_jobs']

        # 3. Process all jobs
        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for job_data in result['jobs']:
            try:
                result_status = await self._upsert_job(
                    company_id=company_id,
                    job_data=job_data,
                    source='lever',
                    force_update=force_rescrape
                )

                if result_status == 'new':
                    new_jobs += 1
                elif result_status == 'updated':
                    updated_jobs += 1
                elif result_status == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                # Expected: Malformed job data - log and skip this specific job
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter - external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue  # OK to continue for this specific job

            except SystemOperationException as e:
                # Critical: Database/network failure - fail fast
                app_logger.error(f"Critical error processing job: {e}")
                raise  # Re-raise to fail the entire scrape

            except Exception as e:
                # Unknown error - treat as critical
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter - external scraper data
                    e
                )

        # 4. Log summary
        app_logger.info(
            f"Lever scrape complete for {company.name}: "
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

    async def scrape_in_house_jobs(
        self,
        company_id: str,
        force_rescrape: bool = False
    ) -> Dict:
        """
        Scrape jobs from a company's in-house career page using OpenAI.

        This method:
        1. Finds the company's career page URL (trying common patterns)
        2. Uses OpenAI to visit the URL and extract all jobs
        3. Stores jobs in the database with deduplication

        Args:
            company_id: Company ID to scrape
            force_rescrape: If True, re-scrape all jobs even if unchanged

        Returns:
            Dict with scraping results:
                - company_name: Company name
                - total_jobs_found: Total jobs extracted
                - new_jobs: Number of new jobs added
                - updated_jobs: Number of existing jobs updated
                - unchanged_jobs: Number of jobs already up-to-date
                - errors: List of errors encountered

        Raises:
            ValidationException: If company not found or has no domain
            SystemOperationException: On scraping failures
        """
        # 1. Get company and validate
        company = await companies_dao.get_by_id(company_id)

        if not company:
            raise ValidationException(
                f"Company not found with ID '{company_id}'. "
                f"Please verify the company exists in the database."
            )

        if not company.domain:
            raise ValidationException(
                f"Company '{company.name}' (ID: {company_id}) does not have a domain configured. "
                f"Please add a domain to the company record or use a different scraping method."
            )

        app_logger.info(f"Starting in-house scrape for {company.name} ({company.domain})")

        # 2. Find career page URL
        career_url = await self._find_career_page(company.domain)

        if not career_url:
            raise ValidationException(
                f"Could not find career page for {company.name} at domain '{company.domain}'. "
                f"Tried common patterns like /careers, /jobs, etc. "
                f"The company may not have a public career page, or it may be at a non-standard URL."
            )

        app_logger.info(f"Found career page for {company.name}: {career_url}")

        # 3. Extract jobs using OpenAI
        try:
            jobs_data = await openai_client.extract_jobs_from_career_page(
                career_url=career_url,
                company_name=company.name
            )
        except Exception as e:
            raise SystemOperationException(
                f"Failed to extract jobs from career page for company '{company.name}' "
                f"at {career_url} using OpenAI",
                e
            )

        total_jobs_found = len(jobs_data)

        if total_jobs_found == 0:
            app_logger.info(f"No jobs found on career page for {company.name}")
            return {
                'company_name': company.name,
                'total_jobs_found': 0,
                'new_jobs': 0,
                'updated_jobs': 0,
                'unchanged_jobs': 0,
                'errors': []
            }

        # 4. Process and store jobs
        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for job_data in jobs_data:
            try:
                result = await self._upsert_job(
                    company_id=company_id,
                    job_data=job_data,
                    source='in_house',
                    force_update=force_rescrape
                )

                if result == 'new':
                    new_jobs += 1
                elif result == 'updated':
                    updated_jobs += 1
                elif result == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                # Expected: Malformed job data - log and skip this specific job
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter - external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue  # OK to continue for this specific job

            except SystemOperationException as e:
                # Critical: Database/network failure - fail fast
                app_logger.error(f"Critical error processing job: {e}")
                raise  # Re-raise to fail the entire scrape

            except Exception as e:
                # Unknown error - treat as critical
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter - external scraper data
                    e
                )

        # 5. Log summary
        app_logger.info(
            f"In-house scrape complete for {company.name}: "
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

    async def _find_career_page(self, domain: str) -> Optional[str]:
        """
        Find career page URL for a domain by trying common URL patterns.

        Args:
            domain: Company domain (e.g., "stripe.com")

        Returns:
            Career page URL if found, None if not found (but network is working)

        Raises:
            SystemOperationException: On unexpected errors
        """
        # Common career page URL patterns
        patterns = [
            f"https://{domain}/careers",
            f"https://{domain}/jobs",
            f"https://{domain}/work-with-us",
            f"https://{domain}/join-us",
            f"https://{domain}/open-positions",
            f"https://{domain}/team/careers",
            f"https://{domain}/company/careers",
            f"https://{domain}/about/careers",
        ]

        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            for url in patterns:
                try:
                    response = await client.get(url)
                    if response.status_code == 200:
                        app_logger.info(f"Found career page via pattern: {url}")
                        return url

                except httpx.HTTPStatusError as e:
                    # Expected: 404, 403, etc. - URL doesn't exist
                    app_logger.debug(f"Career page not at {url}: HTTP {e.response.status_code}")
                    continue  # Try next pattern

                except httpx.ConnectError as e:
                    # Connection failed - could be DNS failure or connection refused
                    app_logger.warning(f"Connection failed for {url}: {e}")
                    continue  # Try next pattern

                except httpx.TimeoutException as e:
                    # Timeout could indicate network issues
                    app_logger.warning(f"Timeout fetching {url}: {e}")
                    continue  # Try next pattern

                except Exception as e:
                    # Unexpected error - fail fast
                    raise SystemOperationException(
                        f"Unexpected error checking career page URL {url}",
                        e
                    )

        # All patterns tried, none found - this is OK
        return None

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

        Raises:
            ValidationException: If required fields are missing or invalid
        """
        # Validate required inputs
        if not company_id or not isinstance(company_id, str) or not company_id.strip():
            raise ValidationException("company_id is required and must be a non-empty string")

        # Validate job_data has required fields
        if 'title' not in job_data or not job_data['title']:
            raise ValidationException(f"Job data missing required field 'title': {job_data}")

        if not isinstance(job_data['title'], str) or not job_data['title'].strip():
            raise ValidationException(f"Job title must be a non-empty string: {job_data.get('title')}")

        # Extract external ID (in_house jobs may not have one)
        external_id = str(job_data.get('id', '')) if 'id' in job_data else None  # noqa: ignore principle linter - external scraper data

        # Source-specific field mapping
        if source == 'in_house':
            # In-house scraper field mapping (from OpenAI extraction)
            posted_date = job_data.get('posting_date')
            location = job_data.get('location', 'Unknown')  # noqa: ignore principle linter - external scraper data
            application_url = job_data.get('job_url')  # May be None
            description = job_data.get('description', '')  # noqa: ignore principle linter - external scraper data
            employment_type = None  # Not extracted by default
            scraper_metadata = None

            # For in-house jobs, we use job_url as external_id if available
            # Otherwise, we'll use title hash for deduplication
            if not external_id and application_url:
                external_id = application_url
            elif not external_id:
                # Generate a hash of title + company for deduplication
                import hashlib
                hash_input = f"{job_data['title']}"
                external_id = hashlib.md5(hash_input.encode()).hexdigest()

        elif source == 'ashby':
            # Ashby field mapping
            posted_date = job_data.get('publishedDate')
            location = job_data.get('locationName', 'Unknown')  # noqa: ignore principle linter - external scraper data
            company_slug = job_data['company_slug']  # Required for Ashby URL
            application_url = f"https://jobs.ashbyhq.com/{company_slug}/{external_id}"
            description = None  # List-only scraping - no descriptions yet
            employment_type = job_data.get('employmentType')

            # Store Ashby-specific fields in scraper_metadata JSONB
            scraper_metadata = {
                'workplace_type': job_data.get('workplaceType'),
                'compensation_summary': job_data.get('compensationTierSummary'),
                'team_name': job_data.get('teamName'),
                'department_name': job_data.get('departmentName'),
                'updated_at': job_data.get('updatedAt'),
                'secondary_locations': job_data.get('secondaryLocations', [])  # noqa: ignore principle linter - external scraper data
            }

        elif source == 'greenhouse':
            # Greenhouse field mapping
            posted_date = job_data.get('published_at')
            location = job_data.get('location', 'Unknown')  # noqa: ignore principle linter - external scraper data
            application_url = job_data['absolute_url']
            description = job_data.get('content', '')  # noqa: ignore principle linter - external scraper data
            employment_type = None  # Greenhouse doesn't provide this
            scraper_metadata = None

        elif source == 'lever':
            # Lever field mapping
            posted_date = job_data.get('published_at')  # Only available on detail page
            location = job_data.get('location', 'Unknown')  # noqa: ignore principle linter - external scraper data
            application_url = job_data['absolute_url']
            description = job_data.get('content')  # None for list-only scraping
            employment_type = job_data.get('employment_type')  # Already normalized

            # Store Lever-specific fields in scraper_metadata JSONB
            scraper_metadata = {
                'workplace_type': job_data.get('workplace_type'),  # Remote/Hybrid/On-site
                'department': job_data.get('department'),  # Lever's optional team field
            }

        else:
            # Unsupported source
            raise ValidationException(f"Unsupported job board source: {source}")

        # Parse posted_date if it's a string
        if posted_date and isinstance(posted_date, str):
            try:
                parsed_date = date_parser.parse(posted_date)
                # Convert to UTC and make timezone-naive for PostgreSQL
                if parsed_date.tzinfo is not None:
                    posted_date = parsed_date.astimezone(timezone.utc).replace(tzinfo=None)
                else:
                    posted_date = parsed_date
            except Exception:
                posted_date = None  # If parsing fails, set to None

        # Transform to our schema
        job_obj = {
            'company_id': company_id,
            'title': job_data['title'],
            'location': location,
            'application_url': application_url,
            'external_id': external_id,
            'scraper_source': source,
            'description': description,
            'posted_date': posted_date,
            'employment_type': employment_type,
            'scraper_metadata': scraper_metadata,
            'raw_data': job_data  # Store full JSON for debugging/reprocessing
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
