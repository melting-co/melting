"""Business logic for job entity operations and scraping orchestration"""
import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from dateutil import parser as date_parser

from melting.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Cache freshness threshold
FRESHNESS_DAYS = 7

# Scraping constants
SCRAPE_TIMEOUT_SECONDS = 15.0
SCRAPE_IN_PROGRESS_TIMEOUT = 60  # seconds


class JobManager:
    """Manager for job entity CRUD, scraping orchestration, and find_jobs logic"""

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """Fetch job from database, raising ResourceNotFoundException if not found."""
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")
        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")
        return job.model_dump()

    async def create_job(
        self,
        company_id: str,
        title: str,
        application_url: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create or update a job.

        If a job with the same company_id and application_url exists, it will be updated.
        Otherwise, a new job is created.

        Args:
            company_id: Company UUID
            title: Job title
            application_url: Job application URL
            **kwargs: Additional job fields

        Returns:
            Job data as dict
        """
        from melting.core.dao import companies_dao, jobs_dao

        # Validation
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        if not title or not title.strip():
            raise ValidationException("Job title is required")

        if not application_url or not application_url.strip():
            raise ValidationException("Application URL is required")

        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ValidationException("Invalid company ID")

        application_url = application_url.strip()

        # Check if job already exists (deduplication by company_id + application_url)
        existing_job = await jobs_dao.get_by_company_and_url(company_id, application_url)

        if existing_job:
            # Update existing job
            update_data = {
                "title": title.strip(),
                **kwargs
            }
            job = await jobs_dao.update(str(existing_job.id), update_data)
        else:
            # Create new job
            data = {
                "company_id": company_id,
                "title": title.strip(),
                "application_url": application_url,
                **kwargs
            }
            job = await jobs_dao.create(data)

        return job.model_dump()

    async def search_jobs(
        self,
        company_id: Optional[str] = None,
        title: Optional[str] = None,
        location: Optional[str] = None,
        role_type: Optional[str] = None,
        is_active: bool = True,
        scraped_after: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Query jobs with optional filters, returning paginated results."""
        from melting.core.dao import jobs_dao

        jobs = await jobs_dao.search(
            company_id=company_id,
            title=title,
            location=location,
            role_type=role_type,
            is_active=is_active,
            scraped_after=scraped_after,
            limit=limit,
            offset=offset
        )

        return {
            "jobs": [j.model_dump() for j in jobs],
            "count": len(jobs),
            "limit": limit,
            "offset": offset
        }

    async def get_active_jobs_by_company_with_tracking(
        self,
        company_id: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get active jobs for a company with user tracking status.

        Includes is_tracked and tracking_status fields in each job.

        Args:
            company_id: Company UUID
            user_id: User UUID (for tracking status)

        Returns:
            List of job dicts with tracking fields
        """
        from melting.core.dao import jobs_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")
        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await jobs_dao.get_active_by_company_with_tracking(company_id, user_id)

    async def deactivate_job(self, job_id: str) -> Dict[str, Any]:
        """Mark job as inactive."""
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")
        job = await jobs_dao.deactivate(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")
        return job.model_dump()

    async def bulk_upsert_jobs(self, jobs_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Bulk upsert jobs (for scraper use)"""
        from melting.core.dao import jobs_dao

        if not jobs_data:
            raise ValidationException("Jobs data is required")

        # Validate each job has required fields
        for job_data in jobs_data:
            if not job_data.get("company_id"):
                raise ValidationException("Each job must have a company_id")
            if not job_data.get("title"):
                raise ValidationException("Each job must have a title")
            if not job_data.get("application_url"):
                raise ValidationException("Each job must have an application_url")

        jobs = await jobs_dao.bulk_upsert(jobs_data)

        return {
            "jobs": [j.model_dump() for j in jobs],
            "count": len(jobs)
        }

    # =========================================================================
    # Job Discovery / Scraping Orchestration
    # =========================================================================

    async def find_jobs_for_company(
        self,
        company_id: str,
        role_filter: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Find jobs for a company, scraping if cache is stale.

        This method consolidates logic from the deleted job_discovery_service:
        - Concurrency control (scrape_started_at)
        - Domain discovery if missing
        - Job board URL discovery if missing
        - Platform selection and scraping with timeout

        Args:
            company_id: Company ID
            role_filter: Optional title filter
            limit: Max jobs to return

        Returns:
            Dict with jobs list, count, and metadata

        Raises:
            ValidationException: If company_id invalid
            ResourceNotFoundException: If company not found
        """
        from melting.core.companies.company_manager import company_manager
        from melting.core.dao import companies_dao

        # 1. Validate company exists
        company = await company_manager.get_company(company_id)

        # 2. Check for fresh jobs (fast path)
        cutoff = datetime.utcnow() - timedelta(days=FRESHNESS_DAYS)
        cached = await self.search_jobs(
            company_id=company_id,
            title=role_filter,
            scraped_after=cutoff,
            limit=limit
        )

        if cached["jobs"]:
            return {
                "jobs": cached["jobs"],
                "count": len(cached["jobs"]),
                "source": "cache",
                "message": f"Found {len(cached['jobs'])} cached jobs"
            }

        # 3. Concurrency control - check if scrape already in progress
        scrape_started = company.get("scrape_started_at")
        if scrape_started:
            elapsed = (datetime.utcnow() - scrape_started).total_seconds()
            if elapsed < SCRAPE_IN_PROGRESS_TIMEOUT:
                app_logger.info(f"Scrape in progress for {company_id}, waiting...")
                await asyncio.sleep(10)
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "in_progress",
                    "message": "Another scrape was in progress"
                }

        # 4. Mark scrape started
        await companies_dao.update(company_id, {"scrape_started_at": datetime.utcnow()})

        try:
            # 5. Ensure company has job board URLs (discovery if missing)
            job_board_urls = company.get("job_board_urls") or {}
            if not any(job_board_urls.values()):
                job_board_urls = await self._discover_job_board_urls(company_id, company)

            # 6. Select platform and scrape
            platform = None
            scrape_result = None
            for p in ['greenhouse', 'lever', 'ashby']:
                if url := job_board_urls.get(p):
                    platform = p
                    try:
                        async with asyncio.timeout(SCRAPE_TIMEOUT_SECONDS):
                            scrape_result = await self._scrape_and_persist_jobs(
                                company_id, p, url
                            )
                    except asyncio.TimeoutError:
                        app_logger.warning(f"Scrape timeout for company {company_id} ({p})")
                        scrape_result = {
                            "total_jobs_found": 0,
                            "new_jobs": 0,
                            "message": f"Scraping timed out after {SCRAPE_TIMEOUT_SECONDS}s"
                        }
                    break

            if not platform:
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "none",
                    "message": "No supported job board found (Greenhouse, Lever, or Ashby)"
                }

            # 7. Query DB for jobs (scraping persists to DB)
            jobs_result = await self.search_jobs(
                company_id=company_id,
                title=role_filter,
                limit=limit
            )

            return {
                "jobs": jobs_result["jobs"],
                "count": len(jobs_result["jobs"]),
                "source": platform,
                "scrape_info": scrape_result,
                "message": scrape_result["message"]
            }

        finally:
            # 8. Clear scrape in progress
            await companies_dao.update(company_id, {"scrape_started_at": None})

    async def _discover_job_board_urls(
        self,
        company_id: str,
        company: Dict
    ) -> Dict[str, str]:
        """
        Discover job board URLs for a company if missing.

        Args:
            company_id: Company UUID
            company: Company dict (already fetched)

        Returns:
            Dict of job board URLs: {greenhouse: url, lever: url, ashby: url}
        """
        from melting.core.dao import companies_dao
        from melting.core.helpers.domain_finder import find_domain
        from melting.core.helpers.job_board_discovery import discover_job_boards

        # Discover domain if missing
        domain = company.get("domain")
        if not domain:
            app_logger.info(f"Discovering domain for company {company_id}")
            domain_result = await find_domain(company["name"])
            domain = domain_result["domain"]

        # Discover job board URLs
        app_logger.info(f"Discovering job board URLs for company {company_id}")
        discovery_result = await discover_job_boards(
            company_name=company["name"],
            company_id=company_id,
            company_website=company.get("website")
        )
        urls = discovery_result["urls"]
        job_board_urls = {
            'greenhouse': urls.get("greenhouse_url"),
            'lever': urls.get("lever_url"),
            'ashby': urls.get("ashby_url"),
        }

        if not any(job_board_urls.values()):
            raise ValidationException(
                f"Job board discovery found no supported platforms for company '{company['name']}'. "
                f"Supported platforms: Greenhouse, Lever, Ashby."
            )

        await companies_dao.update(company_id, {"job_board_urls": job_board_urls})

        return job_board_urls

    # =========================================================================
    # Platform Scraping
    # =========================================================================

    async def _scrape_and_persist_jobs(
        self,
        company_id: str,
        platform: str,
        platform_url: str,
        force_rescrape: bool = False
    ) -> Dict[str, Any]:
        """
        Scrape jobs from a platform and persist to database.

        This is the business logic layer for scraping. It:
        - Calls the appropriate client directly (no scraper middleman)
        - Maps platform-specific fields to our schema
        - Deduplicates against existing jobs
        - Persists new/updated jobs

        Args:
            company_id: Company UUID
            platform: Platform name (greenhouse, lever, ashby)
            platform_url: URL to scrape
            force_rescrape: If True, re-scrape all jobs even if unchanged

        Returns:
            Dict with scraping stats (total_jobs_found, new_jobs, updated_jobs, etc.)
        """
        from melting.connectors.ashby_client import ashby_client
        from melting.connectors.greenhouse_client import greenhouse_client
        from melting.connectors.lever_client import lever_client

        app_logger.info(f"Starting {platform} scrape for company {company_id}: {platform_url}")

        # Fetch raw jobs from appropriate client
        try:
            if platform == 'greenhouse':
                raw_result = await greenhouse_client.fetch_all_jobs(platform_url)
                company_slug = None
            elif platform == 'lever':
                raw_result = await lever_client.fetch_jobs(platform_url, page=1)
                company_slug = None
            elif platform == 'ashby':
                raw_result = await ashby_client.fetch_jobs(platform_url, page=1)
                company_slug = raw_result.get('company_slug')
            else:
                raise ValidationException(f"Unsupported platform: {platform}")
        except ValidationException:
            raise
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from {platform} at {platform_url}",
                e
            )

        # Process and persist each job
        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for raw_job in raw_result["jobs"]:
            try:
                # Add company_slug for Ashby URL construction
                if platform == 'ashby' and company_slug:
                    raw_job['company_slug'] = company_slug

                result = await self._process_scraped_job(
                    company_id, raw_job, platform, force_rescrape
                )

                if result == 'new':
                    new_jobs += 1
                elif result == 'updated':
                    updated_jobs += 1
                elif result == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                # Expected: Malformed job data - log and skip this specific job
                error_msg = f"Skipping invalid job {raw_job.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter  # external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue

            except SystemOperationException as e:
                # Critical: Database/network failure - fail fast
                app_logger.error(f"Critical error processing job: {e}")
                raise

            except Exception as e:
                # Unknown error - treat as critical
                raise SystemOperationException(
                    f"Unexpected error processing job {raw_job.get('title', 'Unknown')}",  # noqa: ignore principle linter  # external scraper data
                    e
                )

        app_logger.info(
            f"{platform} scrape complete for company {company_id}: "
            f"{new_jobs} new, {updated_jobs} updated, {unchanged_jobs} unchanged, "
            f"{len(errors)} errors"
        )

        return {
            "total_jobs_found": raw_result["total_jobs"],
            "new_jobs": new_jobs,
            "updated_jobs": updated_jobs,
            "unchanged_jobs": unchanged_jobs,
            "errors": errors,
            "message": f"Found {raw_result['total_jobs']} jobs ({new_jobs} new)"
        }

    async def scrape_in_house_jobs(
        self,
        company_id: str,
        force_rescrape: bool = False
    ) -> Dict[str, Any]:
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
            Dict with scraping results (total_jobs_found, new_jobs, etc.)

        Raises:
            ValidationException: If company not found or has no domain
            SystemOperationException: On scraping failures
        """
        from melting.connectors.openai_client import openai_client
        from melting.core.dao import companies_dao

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
                result = await self._process_scraped_job(
                    company_id=company_id,
                    raw_job=job_data,
                    platform='in_house',
                    force_update=force_rescrape
                )

                if result == 'new':
                    new_jobs += 1
                elif result == 'updated':
                    updated_jobs += 1
                elif result == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: ignore principle linter  # external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue

            except SystemOperationException as e:
                app_logger.error(f"Critical error processing job: {e}")
                raise

            except Exception as e:
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: ignore principle linter  # external scraper data
                    e
                )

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
            Career page URL if found, None if not found

        Raises:
            SystemOperationException: On unexpected errors
        """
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
                    app_logger.debug(f"Career page not at {url}: HTTP {e.response.status_code}")
                    continue

                except httpx.ConnectError as e:
                    app_logger.warning(f"Connection failed for {url}: {e}")
                    continue

                except httpx.TimeoutException as e:
                    app_logger.warning(f"Timeout fetching {url}: {e}")
                    continue

                except Exception as e:
                    raise SystemOperationException(
                        f"Unexpected error checking career page URL {url}",
                        e
                    )

        return None

    # =========================================================================
    # Job Processing / Field Mapping
    # =========================================================================

    async def _process_scraped_job(
        self,
        company_id: str,
        raw_job: Dict,
        platform: str,
        force_update: bool = False
    ) -> str:
        """
        Process a single scraped job: map fields, dedupe, persist.

        Args:
            company_id: Company ID
            raw_job: Raw job data from source
            platform: Job source ('greenhouse', 'lever', 'ashby', 'in_house')
            force_update: If True, always update even if unchanged

        Returns:
            'new', 'updated', or 'unchanged'

        Raises:
            ValidationException: If required fields are missing or invalid
        """
        from melting.core.dao import jobs_dao

        # Validate required inputs
        if not company_id or not isinstance(company_id, str) or not company_id.strip():
            raise ValidationException("company_id is required and must be a non-empty string")

        if 'title' not in raw_job or not raw_job['title']:
            raise ValidationException(f"Job data missing required field 'title': {raw_job}")

        if not isinstance(raw_job['title'], str) or not raw_job['title'].strip():
            raise ValidationException(f"Job title must be a non-empty string: {raw_job.get('title')}")

        # Map fields based on platform
        job_obj = self._map_job_fields(company_id, raw_job, platform)

        # Check if job already exists by external_id + source
        existing_job = await jobs_dao.get_by_external_id(job_obj['external_id'], platform)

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

    def _map_job_fields(self, company_id: str, raw_job: Dict, platform: str) -> Dict:
        """
        Map platform-specific fields to our job schema.

        Handles field name differences between platforms:
        - Greenhouse: published_at, absolute_url, content
        - Lever: published_at, absolute_url, employment_type
        - Ashby: publishedDate, locationName, employmentType
        - In-house: posting_date, job_url, description
        """
        # Extract external ID (in_house jobs may not have one)
        external_id = str(raw_job.get('id', '')) if 'id' in raw_job else None  # noqa: ignore principle linter  # external scraper data

        if platform == 'in_house':
            posted_date = raw_job.get('posting_date')
            location = raw_job.get('location', 'Unknown')  # noqa: ignore principle linter  # external scraper data
            application_url = raw_job.get('job_url')
            description = raw_job.get('description', '')  # noqa: ignore principle linter  # external scraper data
            employment_type = None
            scraper_metadata = None

            # For in-house jobs, use job_url as external_id if available
            if not external_id and application_url:
                external_id = application_url
            elif not external_id:
                hash_input = f"{raw_job['title']}"
                external_id = hashlib.md5(hash_input.encode()).hexdigest()  # noqa: S324  # For deduplication, not security

        elif platform == 'ashby':
            posted_date = raw_job.get('publishedDate')
            location = raw_job.get('locationName', 'Unknown')  # noqa: ignore principle linter  # external scraper data
            company_slug = raw_job['company_slug']
            application_url = f"https://jobs.ashbyhq.com/{company_slug}/{external_id}"
            description = None
            employment_type = raw_job.get('employmentType')

            scraper_metadata = {
                'workplace_type': raw_job.get('workplaceType'),
                'compensation_summary': raw_job.get('compensationTierSummary'),
                'team_name': raw_job.get('teamName'),
                'department_name': raw_job.get('departmentName'),
                'updated_at': raw_job.get('updatedAt'),
                'secondary_locations': raw_job.get('secondaryLocations', [])  # noqa: ignore principle linter  # external scraper data
            }

        elif platform == 'greenhouse':
            posted_date = raw_job.get('published_at')
            location = raw_job.get('location', 'Unknown')  # noqa: ignore principle linter  # external scraper data
            application_url = raw_job['absolute_url']
            description = raw_job.get('content', '')  # noqa: ignore principle linter  # external scraper data
            employment_type = None
            scraper_metadata = None

        elif platform == 'lever':
            posted_date = raw_job.get('published_at')
            location = raw_job.get('location', 'Unknown')  # noqa: ignore principle linter  # external scraper data
            application_url = raw_job['absolute_url']
            description = raw_job.get('content')
            employment_type = raw_job.get('employment_type')

            scraper_metadata = {
                'workplace_type': raw_job.get('workplace_type'),
                'department': raw_job.get('department'),
            }

        else:
            raise ValidationException(f"Unsupported job board source: {platform}")

        # Parse posted_date if it's a string
        if posted_date and isinstance(posted_date, str):
            try:
                parsed_date = date_parser.parse(posted_date)
                if parsed_date.tzinfo is not None:
                    posted_date = parsed_date.astimezone(timezone.utc).replace(tzinfo=None)
                else:
                    posted_date = parsed_date
            except Exception:
                posted_date = None

        return {
            'company_id': company_id,
            'title': raw_job['title'],
            'location': location,
            'application_url': application_url,
            'external_id': external_id,
            'scraper_source': platform,
            'description': description,
            'posted_date': posted_date,
            'employment_type': employment_type,
            'scraper_metadata': scraper_metadata,
            'raw_data': raw_job
        }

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


# Global singleton instance
job_manager = JobManager()


def get_job_manager() -> JobManager:
    """Get the job manager singleton"""
    return job_manager
