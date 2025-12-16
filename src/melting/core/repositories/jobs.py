"""Jobs repository - CRUD operations and search for job entities"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


class JobRepository:
    """Repository for job entity CRUD operations.

    Contains:
    - Create/read/update/delete operations
    - Input validation (required fields, formats)
    - Deduplication checks
    - Search/filter operations

    Does NOT contain:
    - External API calls (scraping, job board discovery)
    - User-specific tracking state
    - Workflow orchestration
    """

    async def get(self, job_id: str) -> Dict[str, Any]:
        """
        Fetch job by ID.

        Args:
            job_id: Job UUID

        Returns:
            Job data dict
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def create(
        self,
        company_id: str,
        title: str,
        application_url: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create or update a job (upsert by company_id + application_url).

        If a job with the same company_id and application_url exists, it will be updated.
        Otherwise, a new job is created.

        Args:
            company_id: Company UUID
            title: Job title
            application_url: Job application URL
            **kwargs: Additional job fields (location, description, etc.)

        Returns:
            Job data dict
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

    async def search(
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
        """
        Query jobs with optional filters.

        Args:
            company_id: Filter by company
            title: Filter by title (partial match)
            location: Filter by location
            role_type: Filter by role type
            is_active: Filter by active status (default True)
            scraped_after: Filter by scrape timestamp
            limit: Maximum results (default 100)
            offset: Pagination offset

        Returns:
            Dict with jobs list, count, limit, offset
        """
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

    async def get_active_by_company_with_tracking(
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

    async def deactivate(self, job_id: str) -> Dict[str, Any]:
        """
        Mark job as inactive.

        Args:
            job_id: Job UUID

        Returns:
            Updated job data

        Raises:
            ValidationException: If job_id empty
            ResourceNotFoundException: If job not found
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.deactivate(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def bulk_upsert(self, jobs_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Bulk upsert jobs.

        Used by scrapers to insert/update multiple jobs efficiently.

        Args:
            jobs_data: List of job dicts with required fields:
                - company_id
                - title
                - application_url

        Returns:
            Dict with jobs list and count
        """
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


# Singleton instance
job_repository = JobRepository()


def get_job_repository() -> JobRepository:
    """Get the job repository singleton"""
    return job_repository
