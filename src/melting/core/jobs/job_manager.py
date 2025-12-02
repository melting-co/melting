"""Business logic for managing jobs"""
import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.common.logging import app_logger
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)

# Constants for find_jobs_for_company
PLATFORM_SCRAPERS = {
    'greenhouse': 'scrape_company_greenhouse_jobs',
    'lever': 'scrape_company_lever_jobs',
    'ashby': 'scrape_company_ashby_jobs',
}
FRESHNESS_DAYS = 7
SCRAPE_TIMEOUT_SECONDS = 15.0
SCRAPE_IN_PROGRESS_TIMEOUT = 60  # seconds


class JobManager:
    """Manager for job business logic"""

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """Get job by ID"""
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
        """Search jobs with filters"""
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

    async def get_active_jobs_by_company(self, company_id: str) -> List[Dict[str, Any]]:
        """
        Get all active jobs for a company.

        Args:
            company_id: Company ID

        Returns:
            List of active job dicts
        """
        from melting.core.dao import jobs_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        jobs = await jobs_dao.get_active_by_company(company_id)
        return [j.model_dump() for j in jobs]

    async def deactivate_job(self, job_id: str) -> Dict[str, Any]:
        """Mark job as inactive"""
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

    # ============================================
    # JOB TRACKING METHODS
    # ============================================

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        status: str = "interested",
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Track a job for a user.

        Args:
            user_id: User ID
            job_id: Job ID
            status: Tracking status (interested, applied, interviewing, rejected, offer, not_interested)
            notes: Tracking notes
            applied_at: When user applied (datetime)

        Returns:
            User-job relationship dict
        """
        from melting.core.dao import jobs_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        # Verify job exists
        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        # Valid statuses
        valid_statuses = ["interested", "applied", "interviewing", "rejected", "offer", "not_interested"]
        if status not in valid_statuses:
            raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        return await user_relations_dao.track_job(user_id, job_id, status, notes, applied_at)

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """Stop tracking a job"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        return await user_relations_dao.untrack_job(user_id, job_id)

    async def update_job_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Update job tracking status, notes, or applied_at"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        # Validate status if provided
        if status:
            valid_statuses = ["interested", "applied", "interviewing", "rejected", "offer", "not_interested"]
            if status not in valid_statuses:
                raise ValidationException(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        tracking = await user_relations_dao.update_job_tracking(user_id, job_id, status, notes, applied_at)
        if not tracking:
            raise ResourceNotFoundException("Job tracking not found")

        return tracking

    async def mark_job_applied(
        self,
        user_id: str,
        job_id: str,
        applied_at: Optional[Any] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Mark a job as applied"""
        from datetime import datetime

        if applied_at is None:
            applied_at = datetime.now()

        return await self.update_job_tracking(
            user_id=user_id,
            job_id=job_id,
            status="applied",
            applied_at=applied_at,
            notes=notes
        )

    async def get_tracked_jobs(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all jobs user is tracking"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_jobs(user_id, status)

    async def get_job_tracking_status(self, user_id: str, job_id: str) -> Optional[Dict[str, Any]]:
        """Get tracking status for a specific job"""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        return await user_relations_dao.get_job_tracking(user_id, job_id)

    # ============================================
    # FIND JOBS FOR COMPANY (with auto-discovery)
    # ============================================

    async def find_jobs_for_company(
        self,
        company_id: str,
        role_filter: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Find jobs for a company, discovering and scraping if needed.

        Flow:
        1. Validate company exists
        2. Check for fresh jobs (< 7 days old) - fast path
        3. Check if scrape already in progress (concurrency control)
        4. Mark scrape started
        5. Discover domain if missing
        6. Discover job board URLs if missing
        7. Scrape from ATS with timeout
        8. Clear scrape in progress
        9. Return jobs

        Args:
            company_id: Company ID
            role_filter: Optional title filter
            limit: Max jobs to return

        Returns:
            Dict with jobs list, count, and metadata

        Raises:
            ValidationException: If company_id invalid
            ResourceNotFoundException: If company not found
            SystemOperationException: On unexpected failures
        """
        from melting.core.companies.company_manager import company_manager
        from melting.core.dao import companies_dao
        from melting.core.scraping.scraping_manager import scraping_manager
        from melting.core.utils.domain_finder import find_domain
        from melting.core.utils.job_board_discovery import discover_job_boards

        # 1. Validate company exists
        company = await company_manager.get_company(company_id)

        # 2. Check for fresh jobs (fast path)
        cutoff = datetime.utcnow() - timedelta(days=FRESHNESS_DAYS)
        existing_jobs = await self.search_jobs(
            company_id=company_id,
            title=role_filter,
            scraped_after=cutoff,
            limit=limit
        )

        if existing_jobs["jobs"]:
            return {
                "jobs": existing_jobs["jobs"],
                "count": len(existing_jobs["jobs"]),
                "source": "cache",
                "message": f"Found {len(existing_jobs['jobs'])} cached jobs"
            }

        # 3. Check if scrape already in progress (concurrency control)
        scrape_started = company.get("scrape_started_at")
        if scrape_started:
            elapsed = (datetime.utcnow() - scrape_started).total_seconds()
            if elapsed < SCRAPE_IN_PROGRESS_TIMEOUT:
                app_logger.info(f"Scrape in progress for {company_id}, waiting...")
                await asyncio.sleep(10)
                # Return whatever is in DB after waiting
                result = await self.search_jobs(
                    company_id=company_id,
                    title=role_filter,
                    limit=limit
                )
                return {
                    "jobs": result["jobs"],
                    "count": len(result["jobs"]),
                    "source": "in_progress",
                    "message": "Another scrape was in progress. Returning available jobs."
                }

        # 4. Mark scrape started (for concurrency control)
        await companies_dao.update(company_id, {"scrape_started_at": datetime.utcnow()})

        try:
            # 5. Discover domain if missing
            domain = company.get("domain")
            if not domain:
                app_logger.info(f"Discovering domain for company {company_id}")
                domain_result = await find_domain(company["name"])
                domain = domain_result["domain"]

            # 6. Discover job board URLs if missing
            job_board_urls = company.get("job_board_urls") or {}
            if not any(job_board_urls.values()):
                app_logger.info(f"Discovering job board URLs for company {company_id}")
                discovery_result = await discover_job_boards(
                    company_name=company["name"],
                    company_id=company_id,
                    company_website=company.get("website")
                )
                # Use returned URLs directly (already persisted by discover_job_boards)
                urls = discovery_result["urls"]
                job_board_urls = {
                    'greenhouse': urls.get("greenhouse_url"),
                    'lever': urls.get("lever_url"),
                    'ashby': urls.get("ashby_url"),
                }

            # 7. Scrape from ATS
            platform = None
            for p in ['greenhouse', 'lever', 'ashby']:
                if job_board_urls.get(p):
                    platform = p
                    break

            if not platform:
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "none",
                    "message": "No supported job board found. This company does not use Greenhouse, Lever, or Ashby."
                }

            # Get scraper method and call with timeout
            scraper_method_name = PLATFORM_SCRAPERS[platform]
            scraper_method = getattr(scraping_manager, scraper_method_name)

            scrape_result = None
            try:
                async with asyncio.timeout(SCRAPE_TIMEOUT_SECONDS):
                    scrape_result = await scraper_method(company_id)
            except asyncio.TimeoutError:
                app_logger.warning(f"Scrape timeout for company {company_id} ({platform})")
                return {
                    "jobs": [],
                    "count": 0,
                    "source": "timeout",
                    "message": f"Job scraping timed out after {SCRAPE_TIMEOUT_SECONDS}s. The {platform} job board may be slow."
                }

            # 9. Query and return jobs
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
                "message": f"Found {scrape_result.get('total_jobs_found', 0)} jobs ({scrape_result.get('new_jobs', 0)} new)"  # noqa: ignore principle linter - scraper result
            }

        finally:
            # 8. Clear scrape in progress (always runs, even on exception)
            await companies_dao.update(company_id, {"scrape_started_at": None})


# Global singleton instance
job_manager = JobManager()


def get_job_manager() -> JobManager:
    """Get the job manager singleton"""
    return job_manager
