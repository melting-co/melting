"""Job discovery - scraping jobs from external job boards and career pages"""

import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from urllib.parse import urlparse

from dateutil import parser as date_parser

from melting.core.exceptions import (
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

if TYPE_CHECKING:
    from melting.scrapers.career_page.models import CareerScrapeResult, ExtractedJob

# Constants
FRESHNESS_DAYS = 7
SCRAPE_TIMEOUT_SECONDS = 15.0
SCRAPE_IN_PROGRESS_TIMEOUT = 60


class JobDiscovery:
    """Discovers and scrapes jobs from external job boards (Greenhouse, Lever, Ashby)."""

    async def find_jobs_for_company(
        self,
        company_id: str,
        role_filter: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Find jobs for a company, scraping if cache is stale."""
        from melting.core.dao import companies_dao
        from melting.core.repositories import company_repository, job_repository

        company = await company_repository.get(company_id)

        # Check for fresh cached jobs
        cutoff = datetime.utcnow() - timedelta(days=FRESHNESS_DAYS)
        cached = await job_repository.search(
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

        # Check if scrape already in progress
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

        # Mark scrape started
        await companies_dao.update(company_id, {"scrape_started_at": datetime.utcnow()})

        try:
            # Discover job board URLs if missing
            job_board_urls = company.get("job_board_urls") or {}
            if not any(job_board_urls.values()):
                job_board_urls = await self._discover_job_board_urls(company_id, company)

            # Select platform and scrape
            platform = None
            scrape_result = None
            ats_scrape_failed = False
            for p in ['greenhouse', 'lever', 'ashby']:
                if url := job_board_urls.get(p):
                    platform = p
                    try:
                        async with asyncio.timeout(SCRAPE_TIMEOUT_SECONDS):
                            scrape_result = await self._scrape_and_persist_jobs(company_id, p, url)
                    except asyncio.TimeoutError:
                        app_logger.warning(f"Scrape timeout for company {company_id} ({p})")
                        scrape_result = {
                            "total_jobs_found": 0,
                            "new_jobs": 0,
                            "message": f"Scraping timed out after {SCRAPE_TIMEOUT_SECONDS}s"
                        }
                        ats_scrape_failed = True
                    except SystemOperationException as e:
                        # ATS scrape failed - likely redirect to internal career page or changed structure
                        app_logger.warning(
                            f"ATS scrape failed for {company['name']} ({p}), queuing for career page scrape: {e}"
                        )
                        ats_scrape_failed = True
                        scrape_result = {
                            "total_jobs_found": 0,
                            "new_jobs": 0,
                            "message": f"ATS scrape failed, queued for career page scraping"
                        }
                    break

            # If ATS scrape failed (timeout or parsing error), queue for career page scraping
            if ats_scrape_failed:
                await companies_dao.update(company_id, {"job_scrape_status": "pending"})
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "queued_for_career_scrape",
                    "message": f"ATS scrape failed. {company['name']} has been queued for career page scraping."
                }

            if not platform:
                # No standard job boards found - queue for career page scraping
                app_logger.info(
                    f"No standard job boards for {company['name']} (ID: {company_id}). "
                    f"Setting job_scrape_status='pending' for nightly career page scraper."
                )
                await companies_dao.update(company_id, {"job_scrape_status": "pending"})
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "queued_for_career_scrape",
                    "message": f"No standard job boards found. {company['name']} has been queued for career page scraping."
                }

            # Query DB for scraped jobs
            jobs_result = await job_repository.search(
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
            await companies_dao.update(company_id, {"scrape_started_at": None})

    async def _discover_job_board_urls(self, company_id: str, company: Dict) -> Dict[str, str]:
        """Discover job board URLs for a company using pattern matching."""
        from melting.core.dao import companies_dao
        from melting.core.discovery.job_board_discovery import discover_job_boards

        app_logger.info(f"Discovering job board URLs for company {company_id}")
        discovery_result = await discover_job_boards(
            company_name=company["name"],
            company_id=company_id,
        )
        urls = discovery_result["urls"]
        job_board_urls = {
            'greenhouse': urls.get("greenhouse_url"),  # noqa: external discovery result
            'lever': urls.get("lever_url"),  # noqa: external discovery result
            'ashby': urls.get("ashby_url"),  # noqa: external discovery result
        }

        # Always persist discovered URLs (even if empty, to avoid re-discovery)
        await companies_dao.update(company_id, {"job_board_urls": job_board_urls})

        return job_board_urls

    async def _scrape_and_persist_jobs(
        self,
        company_id: str,
        platform: str,
        platform_url: str,
        force_rescrape: bool = False
    ) -> Dict[str, Any]:
        """Scrape jobs from a platform and persist to database."""
        from melting.connectors.ashby_client import ashby_client
        from melting.connectors.greenhouse_client import greenhouse_client
        from melting.connectors.lever_client import lever_client

        app_logger.info(f"Starting {platform} scrape for company {company_id}: {platform_url}")

        try:
            if platform == 'greenhouse':
                raw_result = await greenhouse_client.fetch_all_jobs(platform_url)
                company_slug = None
            elif platform == 'lever':
                raw_result = await lever_client.fetch_jobs(platform_url, page=1)
                company_slug = None
            elif platform == 'ashby':
                raw_result = await ashby_client.fetch_jobs(platform_url, page=1)
                company_slug = raw_result.get('company_slug')  # noqa: external API response
            else:
                raise ValidationException(f"Unsupported platform: {platform}")
        except ValidationException:
            raise
        except Exception as e:
            raise SystemOperationException(f"Failed to fetch jobs from {platform} at {platform_url}", e)

        new_jobs = 0
        updated_jobs = 0
        unchanged_jobs = 0
        errors = []

        for raw_job in raw_result["jobs"]:
            try:
                if platform == 'ashby' and company_slug:
                    raw_job['company_slug'] = company_slug

                result = await self._process_scraped_job(company_id, raw_job, platform, force_rescrape)

                if result == 'new':
                    new_jobs += 1
                elif result == 'updated':
                    updated_jobs += 1
                elif result == 'unchanged':
                    unchanged_jobs += 1

            except ValidationException as e:
                job_title = raw_job['title'] if 'title' in raw_job else '<unknown>'
                error_msg = f"Skipping invalid job {job_title}: {str(e)}"
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue

            except SystemOperationException:
                raise

            except Exception as e:
                job_title = raw_job['title'] if 'title' in raw_job else '<unknown>'
                raise SystemOperationException(
                    f"Unexpected error processing job {job_title}",
                    e
                )

        app_logger.info(
            f"{platform} scrape complete for company {company_id}: "
            f"{new_jobs} new, {updated_jobs} updated, {unchanged_jobs} unchanged, {len(errors)} errors"
        )

        return {
            "total_jobs_found": raw_result["total_jobs"],
            "new_jobs": new_jobs,
            "updated_jobs": updated_jobs,
            "unchanged_jobs": unchanged_jobs,
            "errors": errors,
            "message": f"Found {raw_result['total_jobs']} jobs ({new_jobs} new)"
        }

    async def _process_scraped_job(
        self,
        company_id: str,
        raw_job: Dict,
        platform: str,
        force_update: bool = False
    ) -> str:
        """Process a single scraped job: map fields, dedupe, persist. Returns 'new', 'updated', or 'unchanged'."""
        from melting.core.dao import jobs_dao

        if not company_id or not isinstance(company_id, str) or not company_id.strip():
            raise ValidationException("company_id is required and must be a non-empty string")

        if 'title' not in raw_job or not raw_job['title']:
            raise ValidationException(f"Job data missing required field 'title': {raw_job}")

        if not isinstance(raw_job['title'], str) or not raw_job['title'].strip():
            raise ValidationException(f"Job title must be a non-empty string: {raw_job.get('title')}")  # noqa: external scraper data

        job_obj = self._map_job_fields(company_id, raw_job, platform)

        existing_job = await jobs_dao.get_by_external_id(job_obj['external_id'], platform)

        if existing_job:
            if force_update or self._job_needs_update(existing_job, job_obj):
                job_obj['application_url'] = existing_job.application_url
                await jobs_dao.update(existing_job.id, job_obj)
                return 'updated'
            else:
                await jobs_dao.update(existing_job.id, {'scraped_at': datetime.utcnow()})
                return 'unchanged'
        else:
            await jobs_dao.create(job_obj)
            return 'new'

    def _map_job_fields(self, company_id: str, raw_job: Dict, platform: str) -> Dict:
        """Map platform-specific fields to our job schema."""
        # External scraper data - fields may not exist
        external_id = str(raw_job['id']) if 'id' in raw_job else None

        if platform == 'ashby':
            posted_date = raw_job.get('publishedDate')  # noqa: external scraper data
            location = raw_job.get('locationName') or 'Unknown'  # noqa: external scraper data
            company_slug = raw_job['company_slug']
            application_url = f"https://jobs.ashbyhq.com/{company_slug}/{external_id}"
            description = None
            employment_type = raw_job.get('employmentType')  # noqa: external scraper data

            scraper_metadata = {
                'workplace_type': raw_job.get('workplaceType'),  # noqa: external scraper data
                'compensation_summary': raw_job.get('compensationTierSummary'),  # noqa: external scraper data
                'team_name': raw_job.get('teamName'),  # noqa: external scraper data
                'department_name': raw_job.get('departmentName'),  # noqa: external scraper data
                'updated_at': raw_job.get('updatedAt'),  # noqa: external scraper data
                'secondary_locations': raw_job.get('secondaryLocations') or []  # noqa: external scraper data
            }

        elif platform == 'greenhouse':
            posted_date = raw_job.get('published_at')  # noqa: external scraper data
            location = raw_job.get('location') or 'Unknown'  # noqa: external scraper data
            application_url = raw_job['absolute_url']
            description = raw_job.get('content') or ''  # noqa: external scraper data
            employment_type = None
            scraper_metadata = None

        elif platform == 'lever':
            posted_date = raw_job.get('published_at')  # noqa: external scraper data
            location = raw_job.get('location') or 'Unknown'  # noqa: external scraper data
            application_url = raw_job['absolute_url']
            description = raw_job.get('content')  # noqa: external scraper data
            employment_type = raw_job.get('employment_type')  # noqa: external scraper data

            scraper_metadata = {
                'workplace_type': raw_job.get('workplace_type'),  # noqa: external scraper data
                'department': raw_job.get('department'),  # noqa: external scraper data
            }

        else:
            raise ValidationException(f"Unsupported job board source: {platform}")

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
        """Determine if a job needs to be updated by comparing key fields."""
        fields_to_compare = ['title', 'location', 'description']

        for field in fields_to_compare:
            existing_value = getattr(existing, field, None)
            new_value = new.get(field)  # noqa: internal dict we just built
            if existing_value != new_value:
                return True

        return False

    # =========================================================================
    # Career Page Scraping
    # =========================================================================

    async def scrape_pending_companies(self) -> Dict[str, Any]:
        """
        Process all pending companies for career page scraping.

        Queries companies with job_scrape_status='pending' and scrapes their
        career pages using the in-house scraper.

        Returns:
            Stats dict with success/failed counts and total jobs found
        """
        from melting.core.dao import companies_dao
        from melting.scrapers.career_page import career_page_scraper

        app_logger.info("=" * 60)
        app_logger.info("Career Page Scrape - Starting")
        app_logger.info("=" * 60)

        pending = await companies_dao.get_by_job_scrape_status('pending')

        if not pending:
            app_logger.info("No pending companies for career scrape")
            return {"success": 0, "failed": 0, "total_jobs": 0}

        app_logger.info(f"Processing {len(pending)} pending companies")

        stats = {"success": 0, "failed": 0, "total_jobs": 0}

        # Mark all as processing before starting batch
        for company in pending:
            await companies_dao.update(company['id'], {'job_scrape_status': 'processing'})

        # Scraper handles browser lifecycle internally, shares one browser across batch
        async for company, result_or_error in career_page_scraper.scrape_batch(pending):
            company_id = company['id']
            company_name = company['name']

            if isinstance(result_or_error, Exception):  # noqa: ignore principle linter - async generator yields either result or exception
                stats["failed"] += 1
                await self._handle_career_scrape_failure(company_id, company_name, result_or_error)
            else:
                processing_result = await self._process_career_scrape_result(
                    company_id=company_id,
                    company_name=company_name,
                    result=result_or_error
                )
                stats["success"] += 1
                stats["total_jobs"] += processing_result['jobs_found']

        app_logger.info("=" * 60)
        app_logger.info(f"Career scrape complete: {stats['success']} success, {stats['failed']} failed, {stats['total_jobs']} jobs")
        app_logger.info("=" * 60)

        return stats

    async def _process_career_scrape_result(
        self,
        company_id: str,
        company_name: str,
        result: "CareerScrapeResult"
    ) -> Dict[str, Any]:
        """
        Process scraped jobs - validation, persistence.

        Args:
            company_id: Company ID
            company_name: Company name (for logging)
            result: CareerScrapeResult from scraper

        Returns:
            Dict with jobs_found count
        """
        from melting.core.dao import companies_dao, jobs_dao

        # Step 1: Validate jobs (business rules)
        valid_jobs = [
            job for job in result.jobs
            if self._is_valid_extracted_job(job)
        ]

        # Step 2: Persist via DAO
        if valid_jobs:
            jobs_data = [
                {
                    "company_id": company_id,
                    "title": job.title,
                    "application_url": job.application_url,
                    "location": job.location,
                    "employment_type": job.employment_type,
                    "scraper_source": "career_page"
                }
                for job in valid_jobs
            ]

            # Check if any jobs share the same application URL
            urls = [job_data["application_url"] for job_data in jobs_data]
            has_duplicate_urls = len(urls) != len(set(urls))

            if has_duplicate_urls:
                # Multiple jobs share the same URL - replace all company jobs
                app_logger.info(
                    f"Detected duplicate application URLs for {company_name}, "
                    f"replacing all company jobs with fresh scrape"
                )

                deleted_count = await jobs_dao.delete_by_company(company_id)
                app_logger.info(f"Deleted {deleted_count} existing jobs for {company_name}")

                # Add unique hashes to URLs so they can be inserted without conflicts
                jobs_data = self._add_url_hashes(jobs_data)

                await jobs_dao.bulk_insert(jobs_data)
            else:
                await jobs_dao.bulk_upsert(jobs_data)

        # Step 3: Update company status
        scrape_status = 'complete' if valid_jobs else 'complete_no_jobs'

        await companies_dao.update(company_id, {
            'career_page_url': result.career_page_url,
            'job_scrape_status': scrape_status,
            'last_job_scrape_at': datetime.now(timezone.utc)
        })

        app_logger.info(f"Processed {len(valid_jobs)} jobs for {company_name}")

        return {"jobs_found": len(valid_jobs)}

    def _is_valid_extracted_job(self, job: "ExtractedJob") -> bool:
        """Validate an extracted job has required fields."""
        if not job.title or not job.title.strip():
            return False

        if not job.application_url:
            return False

        # Validate URL is well-formed
        try:
            parsed = urlparse(job.application_url)
            if parsed.scheme not in ('http', 'https'):
                return False
            if not parsed.netloc:
                return False
        except Exception:
            return False

        return True

    def _add_url_hashes(self, jobs_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Add unique hash fragments to application URLs that share the same base URL.

        Used for companies where all jobs point to the same careers page.
        """
        for job_data in jobs_data:
            # Create deterministic hash from title + location
            unique_string = f"{job_data['title']}-{job_data.get('location', '')}"  # noqa: ignore principle linter - location is optional
            unique_id = hashlib.md5(unique_string.encode()).hexdigest()[:8]  # noqa: S324  # For deduplication, not security

            job_data["application_url"] = f"{job_data['application_url']}#{unique_id}"

        return jobs_data

    async def _handle_career_scrape_failure(
        self,
        company_id: str,
        company_name: str,
        error: Exception
    ) -> None:
        """Handle scrape failure - mark as failed for admin review."""
        from melting.core.dao import companies_dao

        error_msg = str(error)
        app_logger.warning(f"Career scrape failed for {company_name}: {error_msg}")

        await companies_dao.update(company_id, {
            'job_scrape_status': 'failed',
            'scraper_last_error': error_msg[:500]  # Truncate long errors
        })

    async def scrape_single_company(self, company_id: str) -> Dict[str, Any]:
        """
        Scrape a single company's career page.

        Used by admin manual trigger.

        Args:
            company_id: Company UUID to scrape

        Returns:
            Dict with company_id, company_name, jobs_found, career_page_url

        Raises:
            ResourceNotFoundException: If company not found
            SystemOperationException: On scrape failure
        """
        from melting.core.dao import companies_dao
        from melting.core.exceptions import ResourceNotFoundException
        from melting.scrapers.career_page import career_page_scraper

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException(f"Company not found: {company_id}")

        company_name = company.name

        # Mark as processing
        await companies_dao.update(company_id, {'job_scrape_status': 'processing'})

        try:
            result = await career_page_scraper.scrape_company(
                domain=company.domain,
                company_name=company_name,
                career_page_url=company.career_page_url,
            )

            processing_result = await self._process_career_scrape_result(
                company_id=company_id,
                company_name=company_name,
                result=result
            )

            return {
                "company_id": company_id,
                "company_name": company_name,
                "jobs_found": processing_result['jobs_found'],
                "career_page_url": result.career_page_url,
            }

        except Exception as e:
            await self._handle_career_scrape_failure(company_id, company_name, e)
            raise SystemOperationException(f"Failed to scrape career page for {company_name}", e)


# Singleton instance
job_discovery = JobDiscovery()


def get_job_discovery() -> JobDiscovery:
    """Get the job discovery singleton"""
    return job_discovery
