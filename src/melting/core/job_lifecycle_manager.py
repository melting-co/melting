"""
Job lifecycle manager - job application workflow state.

Manages the lifecycle of job applications:
- Adding jobs to pipeline
- Status updates with activity tracking
- Activity timeline
- Interview scheduling
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.dao.models import JobActivity, JobActivityType, JobPriority
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Valid Job Statuses (Source of Truth)
# =============================================================================
# These are the canonical job tracking statuses used throughout the system.
# - interested: User is interested in this job
# - applied: User has applied to this job
# - interviewing: User is in the interview process
# - offer: User received an offer
# - rejected: User was rejected
# - withdrawn: User withdrew from consideration

VALID_JOB_STATUSES = {
    "interested",
    "applied",
    "interviewing",
    "offer",
    "rejected",
    "withdrawn",
}

# Valid priority levels for jobs
VALID_PRIORITIES = {"low", "medium", "high"}

# =============================================================================
# Request Models (API layer)
# =============================================================================


class AddJobActivityRequest(BaseModel):
    """Request to add a job activity."""

    activity_type: JobActivityType
    details: Optional[Dict[str, Any]] = None


class UpdateJobRequest(BaseModel):
    """Request to update a tracked job."""

    status: Optional[str] = None
    priority: Optional[JobPriority] = None
    interview_date: Optional[datetime] = None
    notes: Optional[str] = None


class JobLifecycleManager:
    """
    Manages job application lifecycle and activity tracking.

    Responsibilities:
    - Add jobs to pipeline (batch)
    - Update job status with activity tracking
    - Activity timeline management
    - Interview scheduling
    """

    # =========================================================================
    # JOB PIPELINE (Activity Timeline & Advanced Tracking)
    # =========================================================================

    async def get_tracked_jobs_for_company(
        self,
        user_id: str,
        company_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get all tracked jobs for a company with their pipeline info.

        Returns jobs with status, priority, interview_date, and recent activities.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            List of tracked jobs with recent activities
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        jobs = await jobs_dao.get_user_jobs_for_company(user_id, company_id)

        # Enrich with recent activities
        for job in jobs:
            activities = await job_activities_dao.get_activities_for_job(
                user_id=user_id,
                job_id=job["id"],
                limit=3,
            )
            job["recent_activities"] = [
                {
                    "id": a.id,
                    "activity_type": a.activity_type,
                    "details": a.details,
                    "created_at": a.created_at.isoformat(),
                }
                for a in activities
            ]

        return jobs

    async def add_jobs_to_pipeline(
        self,
        user_id: str,
        company_id: str,
        job_ids: List[str],
        source: str = "manual",
    ) -> Dict[str, Any]:
        """
        Add jobs to the user's pipeline.

        Args:
            user_id: User UUID
            company_id: Company UUID (for validation)
            job_ids: List of job IDs to add
            source: Source of addition ("manual", "hunt")

        Returns:
            Summary of added jobs
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        added = []
        already_tracked = []

        for job_id in job_ids:
            # Check if already tracked
            existing = await jobs_dao.get_job_tracking(user_id, job_id)
            if existing:
                already_tracked.append(job_id)
                continue

            # Verify job belongs to company
            job = await jobs_dao.get_by_id(job_id)
            if not job:
                app_logger.warning(f"Job {job_id} not found, skipping")
                continue
            if str(job.company_id) != company_id:
                app_logger.warning(f"Job {job_id} doesn't belong to company {company_id}")
                continue

            # Add to tracking
            await jobs_dao.track_job(
                user_id=user_id,
                job_id=job_id,
                status="interested",
            )

            # Create activity
            activity_type = (
                JobActivityType.ADDED_FROM_HUNT
                if source == "hunt"
                else JobActivityType.STATUS_CHANGE
            )
            await job_activities_dao.create_activity(
                user_id=user_id,
                job_id=job_id,
                activity_type=activity_type.value,
                details={
                    "source": source,
                    "status": "interested",
                },
            )

            added.append(job_id)

        app_logger.info(
            f"Added {len(added)} jobs to pipeline for user {user_id}, "
            f"{len(already_tracked)} already tracked"
        )

        return {
            "added": added,
            "already_tracked": already_tracked,
            "added_count": len(added),
        }

    async def update_job_status(
        self,
        user_id: str,
        job_id: str,
        new_status: str,
    ) -> Dict[str, Any]:
        """
        Update a job's status and create activity record.

        Args:
            user_id: User UUID
            job_id: Job UUID
            new_status: New status

        Returns:
            Updated job info
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        if new_status not in VALID_JOB_STATUSES:
            raise ValidationException(f"Invalid status: {new_status}")

        # Get current state
        user_job = await jobs_dao.get_job_tracking(user_id, job_id)
        if not user_job:
            raise ValidationException("Job not tracked by user")

        old_status = user_job.get("status")

        # Update status
        await jobs_dao.update_job_tracking(user_id, job_id, status=new_status)

        # Create activity
        activity_type = self._get_activity_type_for_status(new_status)
        await job_activities_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type=activity_type,
            details={
                "from": old_status,
                "to": new_status,
            },
        )

        app_logger.info(
            f"Updated job {job_id} status: {old_status} -> {new_status} for user {user_id}"
        )

        # Return updated job
        return await jobs_dao.get_job_tracking(user_id, job_id)

    async def update_job_pipeline_fields(
        self,
        user_id: str,
        job_id: str,
        updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update pipeline-specific fields (priority, interview_date, etc).

        Args:
            user_id: User UUID
            job_id: Job UUID
            updates: Fields to update

        Returns:
            Updated job info
        """
        from melting.core.dao.jobs_dao import jobs_dao

        # Validate user tracks this job
        user_job = await jobs_dao.get_job_tracking(user_id, job_id)
        if not user_job:
            raise ValidationException("Job not tracked by user")

        # Validate priority if provided
        if "priority" in updates and updates["priority"] not in VALID_PRIORITIES:
            raise ValidationException("Invalid priority")

        # Update fields
        updated = await jobs_dao.update_user_job_pipeline_fields(
            user_id=user_id,
            job_id=job_id,
            updates=updates,
        )

        return updated

    async def add_job_activity(
        self,
        user_id: str,
        job_id: str,
        request: AddJobActivityRequest,
    ) -> JobActivity:
        """
        Add an activity to a job's timeline.

        Args:
            user_id: User UUID
            job_id: Job UUID
            request: Activity details

        Returns:
            Created activity
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Validate user tracks this job
        user_job = await jobs_dao.get_job_tracking(user_id, job_id)
        if not user_job:
            raise ValidationException("Job not tracked by user")

        activity = await job_activities_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type=request.activity_type.value,
            details=request.details,
        )

        app_logger.info(
            f"Added activity {request.activity_type} to job {job_id} for user {user_id}"
        )

        return activity

    async def get_job_timeline(
        self,
        user_id: str,
        job_id: str,
        limit: int = 50,
    ) -> List[JobActivity]:
        """
        Get the activity timeline for a job.

        Args:
            user_id: User UUID
            job_id: Job UUID
            limit: Max activities to return

        Returns:
            List of activities (newest first)
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Validate user tracks this job
        user_job = await jobs_dao.get_job_tracking(user_id, job_id)
        if not user_job:
            raise ValidationException("Job not tracked by user")

        return await job_activities_dao.get_activities_for_job(
            user_id=user_id,
            job_id=job_id,
            limit=limit,
        )

    async def remove_job_from_pipeline(
        self,
        user_id: str,
        job_id: str,
    ) -> bool:
        """
        Remove a job from user's pipeline (also removes activities).

        Args:
            user_id: User UUID
            job_id: Job UUID

        Returns:
            True if removed
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Delete activities first
        await job_activities_dao.delete_activities_for_job(user_id, job_id)

        # Remove from tracking
        result = await jobs_dao.untrack_job(user_id, job_id)

        app_logger.info(f"Removed job {job_id} from pipeline for user {user_id}")

        return result

    async def schedule_interview(
        self,
        user_id: str,
        job_id: str,
        interview_datetime: datetime,
        interview_type: str = "phone",
        interviewer: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> JobActivity:
        """
        Schedule an interview and update job status.

        Args:
            user_id: User UUID
            job_id: Job UUID
            interview_datetime: When the interview is
            interview_type: Type (phone, video, onsite)
            interviewer: Who the interview is with
            notes: Additional notes

        Returns:
            Created activity
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao

        # Update job with interview date
        await jobs_dao.update_user_job_pipeline_fields(
            user_id=user_id,
            job_id=job_id,
            updates={"interview_date": interview_datetime},
        )

        # Update status if not already interviewing
        user_job = await jobs_dao.get_job_tracking(user_id, job_id)
        if user_job and user_job.get("status") not in ["interviewing", "offer"]:
            await self.update_job_status(user_id, job_id, "interviewing")

        # Create activity
        activity = await job_activities_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type=JobActivityType.INTERVIEW_SCHEDULED.value,
            details={
                "datetime": interview_datetime.isoformat(),
                "type": interview_type,
                "with": interviewer,
                "notes": notes,
            },
        )

        app_logger.info(
            f"Scheduled interview for job {job_id} on {interview_datetime} for user {user_id}"
        )

        return activity

    def _get_activity_type_for_status(self, status: str) -> str:
        """Map status to activity type."""
        mapping = {
            "interested": JobActivityType.STATUS_CHANGE.value,
            "applied": JobActivityType.APPLIED.value,
            "interviewing": JobActivityType.STATUS_CHANGE.value,
            "offer": JobActivityType.OFFER_RECEIVED.value,
            "rejected": JobActivityType.REJECTED.value,
            "withdrawn": JobActivityType.STATUS_CHANGE.value,
        }
        return mapping[status]

    # =========================================================================
    # JOB TRACKING (moved from tracking_manager for consolidation)
    # =========================================================================

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        status: str = "interested",
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a job (adds to pipeline with activity).

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: Initial status (default: interested)
            notes: Optional notes
            applied_at: Optional application date

        Returns:
            Tracking record
        """
        from melting.core.dao.job_activities_dao import job_activities_dao
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.exceptions import ResourceNotFoundException

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        if status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        # Check if already tracked
        existing = await jobs_dao.get_job_tracking(user_id, job_id)
        if existing:
            app_logger.info(f"Job {job_id} already tracked by user {user_id}")
            return existing

        # Track the job
        tracking = await jobs_dao.track_job(
            user_id, job_id, status, notes, applied_at
        )

        # Create activity record
        activity_type = self._get_activity_type_for_status(status)
        await job_activities_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type=activity_type,
            details={"status": status, "source": "manual"},
        )

        app_logger.info(f"Tracked job {job_id} with status {status} for user {user_id}")

        return tracking

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """
        Stop tracking a job (alias for remove_job_from_pipeline).

        Args:
            user_id: User UUID
            job_id: Job UUID

        Returns:
            True if untracked
        """
        return await self.remove_job_from_pipeline(user_id, job_id)

    async def get_all_tracked_jobs(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all jobs the user is tracking across all companies.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked jobs
        """
        from melting.core.dao.jobs_dao import jobs_dao

        if status and status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        return await jobs_dao.get_user_jobs(user_id, status)

    async def update_job_metadata(
        self,
        user_id: str,
        job_id: str,
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update job metadata (notes, applied_at) without creating activity.

        For status changes, use update_job_status instead.

        Args:
            user_id: User UUID
            job_id: Job UUID
            notes: New notes (optional)
            applied_at: Application date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.exceptions import ResourceNotFoundException

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        # Update metadata only (no status change = no activity)
        tracking = await jobs_dao.update_job_tracking(
            user_id, job_id, status=None, notes=notes, applied_at=applied_at
        )

        if not tracking:
            raise ResourceNotFoundException("Job tracking not found")

        return tracking


# Singleton instance
job_lifecycle_manager = JobLifecycleManager()


def get_job_lifecycle_manager() -> JobLifecycleManager:
    """Get the job lifecycle manager singleton."""
    return job_lifecycle_manager
