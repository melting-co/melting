"""
Pipeline manager - user's job search pipeline tracking.

Manages:
- Company tracking (user's company pipeline)
- Job tracking (user's job applications + activity timeline)
- Contact tracking (user's contact relationships)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger
from melting.core.pursuit.models import (
    AddJobActivityRequest,
    JobActivity,
    JobActivityType,
)

# Valid company pipeline statuses
VALID_COMPANY_STATUSES = {
    "researching",
    "outreach_started",
    "in_conversation",
    "interviewing",
    "offer",
    "rejected",
    "paused",
}

VALID_PRIORITIES = {"low", "medium", "high"}

# Valid job tracking statuses
VALID_JOB_STATUSES = {
    "interested",
    "applied",
    "interviewing",
    "rejected",
    "offer",
    "not_interested",
}

# Valid contact tracking statuses
VALID_CONTACT_STATUSES = {
    "researching",
    "waiting_for_response",
    "needs_reply",
    "dead_lead",
}


class PipelineManager:
    """
    User's job search pipeline manager.

    Responsibilities:
    - Company tracking (track/untrack, status, priority)
    - Job tracking (track/untrack, application status)
    - Contact tracking (track/untrack, relationship status)
    """

    # =========================================================================
    # COMPANY TRACKING (PIPELINE)
    # =========================================================================

    async def track_company(
        self,
        user_id: str,
        company_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a company (add to pipeline).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Initial status (default: researching)
            notes: Optional notes

        Returns:
            Tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        result = await companies_dao.track_company(
            user_id, company_id, status, notes
        )

        app_logger.info(
            f"Company tracked - user: {user_id}, company: {company_id}, status: {status}"
        )

        return result

    async def untrack_company(self, user_id: str, company_id: str) -> bool:
        """
        Stop tracking a company (remove from pipeline).

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            True if removed
        """
        from melting.core.dao.companies_dao import companies_dao

        result = await companies_dao.untrack_company(user_id, company_id)
        app_logger.info(f"Company untracked - user: {user_id}, company: {company_id}")
        return result

    async def get_company_tracking_status(
        self, user_id: str, company_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get tracking status for a specific company."""
        from melting.core.dao.companies_dao import companies_dao

        return await companies_dao.get_company_tracking(user_id, company_id)

    async def update_company_status(
        self, user_id: str, company_id: str, status: str
    ) -> Dict[str, Any]:
        """
        Update company pipeline status.

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: New status

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        updated = await companies_dao.update_company_status(
            user_id, company_id, status
        )

        app_logger.info(
            f"Company status updated - user: {user_id}, company: {company_id}, "
            f"{tracking['status']} -> {status}"
        )

        return updated

    async def update_company_priority(
        self, user_id: str, company_id: str, priority: str
    ) -> Dict[str, Any]:
        """
        Update company priority.

        Args:
            user_id: User UUID
            company_id: Company UUID
            priority: New priority (low, medium, high)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if priority not in VALID_PRIORITIES:
            raise ValidationException(
                f"Invalid priority: {priority}. Valid: {', '.join(sorted(VALID_PRIORITIES))}"
            )

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        updated = await companies_dao.update_company_priority(
            user_id, company_id, priority
        )

        app_logger.info(
            f"Company priority updated - user: {user_id}, company: {company_id}, priority: {priority}"
        )

        return updated

    async def get_tracked_companies(
        self,
        user_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        Get all companies the user is tracking.

        Args:
            user_id: User UUID
            status: Filter by pipeline status
            priority: Filter by priority
            limit: Max results
            offset: Pagination offset

        Returns:
            {
                "companies": List of tracked companies with details,
                "total": Total count,
                "by_status": Count by status
            }
        """
        from melting.core.dao.pipeline_dao import pipeline_dao

        if status and status not in VALID_COMPANY_STATUSES:
            raise ValidationException(f"Invalid status: {status}")

        if priority and priority not in VALID_PRIORITIES:
            raise ValidationException(f"Invalid priority: {priority}")

        companies = await pipeline_dao.get_pipeline_companies(
            user_id=user_id,
            status=status,
            priority=priority,
            limit=limit,
            offset=offset,
        )

        total = await pipeline_dao.get_pipeline_companies_count(
            user_id=user_id, status=status, priority=priority
        )

        # Get counts by status for UI
        by_status = await pipeline_dao.get_pipeline_summary(user_id)

        return {
            "companies": companies,
            "total": total,
            "by_status": by_status,
            "limit": limit,
            "offset": offset,
        }

    async def update_company_tracking(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update company tracking (status and/or notes).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: New status (optional)
            notes: New notes (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        if status:
            if status not in VALID_COMPANY_STATUSES:
                raise ValidationException(
                    f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
                )
            await companies_dao.update_company_status(user_id, company_id, status)

        if notes is not None:
            await companies_dao.update_company_tracking(
                user_id, company_id, notes=notes
            )

        return await companies_dao.get_company_tracking(user_id, company_id)

    # =========================================================================
    # JOB TRACKING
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
        Start tracking a job.

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: Initial status (default: interested)
            notes: Optional notes
            applied_at: Optional application date

        Returns:
            Tracking record
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        if status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        return await jobs_dao.track_job(
            user_id, job_id, status, notes, applied_at
        )

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """
        Stop tracking a job.

        Args:
            user_id: User UUID
            job_id: Job UUID

        Returns:
            True if untracked
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        return await jobs_dao.untrack_job(user_id, job_id)

    async def update_job_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update job tracking status or metadata.

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: New status (optional)
            notes: New notes (optional)
            applied_at: Application date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        if status and status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        tracking = await jobs_dao.update_job_tracking(
            user_id, job_id, status, notes, applied_at
        )

        if not tracking:
            raise ResourceNotFoundException("Job tracking not found")

        return tracking

    async def get_tracked_jobs(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all jobs the user is tracking.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked jobs
        """
        from melting.core.dao import jobs_dao

        if status and status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        return await jobs_dao.get_user_jobs(user_id, status)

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
                    "type": a.activity_type,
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
            "applied": JobActivityType.APPLIED.value,
            "interviewing": JobActivityType.STATUS_CHANGE.value,
            "offer": JobActivityType.OFFER_RECEIVED.value,
            "rejected": JobActivityType.REJECTED.value,
            "withdrawn": JobActivityType.STATUS_CHANGE.value,
        }
        return mapping[status]

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: Initial status (default: researching)
            notes: Optional notes
            last_activity_date: Optional last activity date
            next_followup_date: Optional next followup date

        Returns:
            Tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """
        Stop tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            True if untracked
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await contacts_dao.untrack_contact(user_id, contact_id)

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update contact tracking status or metadata.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: New status (optional)
            notes: New notes (optional)
            last_activity_date: Last activity date (optional)
            next_followup_date: Next followup date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        tracking = await contacts_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def get_tracked_contacts(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts the user is tracking.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked contacts
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.get_user_contacts(user_id, status)


# Singleton instance
pipeline_manager = PipelineManager()


def get_pipeline_manager() -> PipelineManager:
    """Get the pipeline manager singleton."""
    return pipeline_manager
