"""Business logic for managing jobs"""
from typing import Optional, List, Dict, Any
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class JobManager:
    """Manager for job business logic"""

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """Get job by ID"""
        from melting.core.jobs.jobs_dao import jobs_dao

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
        """Create new job"""
        from melting.core.jobs.jobs_dao import jobs_dao
        from melting.core.companies.companies_dao import companies_dao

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

        # Create job
        data = {
            "company_id": company_id,
            "title": title.strip(),
            "application_url": application_url.strip(),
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
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Search jobs with filters"""
        from melting.core.jobs.jobs_dao import jobs_dao

        jobs = await jobs_dao.search(
            company_id=company_id,
            title=title,
            location=location,
            role_type=role_type,
            is_active=is_active,
            limit=limit,
            offset=offset
        )

        return {
            "jobs": [j.model_dump() for j in jobs],
            "count": len(jobs),
            "limit": limit,
            "offset": offset
        }

    async def deactivate_job(self, job_id: str) -> Dict[str, Any]:
        """Mark job as inactive"""
        from melting.core.jobs.jobs_dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.deactivate(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def bulk_upsert_jobs(self, jobs_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Bulk upsert jobs (for scraper use)"""
        from melting.core.jobs.jobs_dao import jobs_dao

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


# Global singleton instance
job_manager = JobManager()


def get_job_manager() -> JobManager:
    """Get the job manager singleton"""
    return job_manager
