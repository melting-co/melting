"""Business logic for user-job tracking relationships"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException

# Valid tracking statuses
VALID_JOB_TRACKING_STATUSES = {
    "interested",
    "applied",
    "interviewing",
    "rejected",
    "offer",
    "not_interested",
}


class JobTrackingManager:
    """Manager for user-job tracking relationships"""

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        status: str = "interested",
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Start tracking a job for a user.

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

        if status not in VALID_JOB_TRACKING_STATUSES:
            raise ValidationException(f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_TRACKING_STATUSES))}")

        return await user_relations_dao.track_job(user_id, job_id, status, notes, applied_at)

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """Stop tracking a job for a user."""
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
        """Update tracking status, notes, or applied_at for a tracked job."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        if status and status not in VALID_JOB_TRACKING_STATUSES:
            raise ValidationException(f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_TRACKING_STATUSES))}")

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
        """Convenience method to mark a job as applied with timestamp."""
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
        """Fetch all jobs a user is tracking, optionally filtered by status."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_jobs(user_id, status)

    async def get_job_tracking_status(self, user_id: str, job_id: str) -> Optional[Dict[str, Any]]:
        """Fetch tracking status for a specific job, or None if not tracked."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        return await user_relations_dao.get_job_tracking(user_id, job_id)


# Global singleton instance
job_tracking_manager = JobTrackingManager()


def get_job_tracking_manager() -> JobTrackingManager:
    """Get the job tracking manager singleton"""
    return job_tracking_manager
