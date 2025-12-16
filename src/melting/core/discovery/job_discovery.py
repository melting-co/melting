"""Job discovery - scraping jobs from external job boards"""

import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx
from dateutil import parser as date_parser

from melting.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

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
                    break

            if not platform:
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "none",
                    "message": "No supported job board found (Greenhouse, Lever, or Ashby)"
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
        """Discover job board URLs for a company if missing."""
        from melting.core.dao import companies_dao
        from melting.core.discovery.domain_finder import find_domain
        from melting.core.discovery.job_board_discovery import discover_job_boards

        domain = company.get("domain")
        if not domain:
            app_logger.info(f"Discovering domain for company {company_id}")
            domain_result = await find_domain(company["name"])
            domain = domain_result["domain"]

        app_logger.info(f"Discovering job board URLs for company {company_id}")
        discovery_result = await discover_job_boards(
            company_name=company["name"],
            company_id=company_id,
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
                error_msg = f"Skipping invalid job {raw_job.get('title', 'Unknown')}: {str(e)}"  # noqa: external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue

            except SystemOperationException:
                raise

            except Exception as e:
                raise SystemOperationException(
                    f"Unexpected error processing job {raw_job.get('title', 'Unknown')}",  # noqa: external scraper data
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

    async def scrape_in_house_jobs(self, company_id: str, force_rescrape: bool = False) -> Dict[str, Any]:
        """Scrape jobs from a company's in-house career page using OpenAI."""
        from melting.connectors.openai_client import openai_client
        from melting.core.dao import companies_dao

        company = await companies_dao.get_by_id(company_id)

        if not company:
            raise ValidationException(f"Company not found with ID '{company_id}'.")

        if not company.domain:
            raise ValidationException(f"Company '{company.name}' does not have a domain configured.")

        app_logger.info(f"Starting in-house scrape for {company.name} ({company.domain})")

        career_url = await self._find_career_page(company.domain)

        if not career_url:
            raise ValidationException(
                f"Could not find career page for {company.name} at domain '{company.domain}'."
            )

        app_logger.info(f"Found career page for {company.name}: {career_url}")

        try:
            jobs_data = await openai_client.extract_jobs_from_career_page(
                career_url=career_url,
                company_name=company.name
            )
        except Exception as e:
            raise SystemOperationException(
                f"Failed to extract jobs from career page for company '{company.name}'",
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
                error_msg = f"Skipping invalid job {job_data.get('title', 'Unknown')}: {str(e)}"  # noqa: external scraper data
                app_logger.warning(error_msg)
                errors.append(error_msg)
                continue

            except SystemOperationException:
                raise

            except Exception as e:
                raise SystemOperationException(
                    f"Unexpected error processing job {job_data.get('title', 'Unknown')}",  # noqa: external scraper data
                    e
                )

        app_logger.info(
            f"In-house scrape complete for {company.name}: "
            f"{new_jobs} new, {updated_jobs} updated, {unchanged_jobs} unchanged, {len(errors)} errors"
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
        """Find career page URL for a domain by trying common URL patterns."""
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

                except httpx.HTTPStatusError:
                    continue

                except httpx.ConnectError:
                    continue

                except httpx.TimeoutException:
                    continue

                except Exception as e:
                    raise SystemOperationException(f"Unexpected error checking career page URL {url}", e)

        return None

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
        external_id = str(raw_job.get('id', '')) if 'id' in raw_job else None  # noqa: external scraper data

        if platform == 'in_house':
            posted_date = raw_job.get('posting_date')  # noqa: external scraper data
            location = raw_job.get('location') or 'Unknown'  # noqa: external scraper data
            application_url = raw_job.get('job_url')  # noqa: external scraper data
            description = raw_job.get('description') or ''  # noqa: external scraper data
            employment_type = None
            scraper_metadata = None

            if not external_id and application_url:
                external_id = application_url
            elif not external_id:
                hash_input = f"{raw_job['title']}"
                external_id = hashlib.md5(hash_input.encode()).hexdigest()

        elif platform == 'ashby':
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


# Singleton instance
job_discovery = JobDiscovery()


def get_job_discovery() -> JobDiscovery:
    """Get the job discovery singleton"""
    return job_discovery
