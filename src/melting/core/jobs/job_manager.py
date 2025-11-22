"""Business logic for managing jobs"""
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException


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
        """Create new job"""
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
        from melting.core.dao import jobs_dao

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


# Global singleton instance
job_manager = JobManager()


def get_job_manager() -> JobManager:
    """Get the job manager singleton"""
    return job_manager
