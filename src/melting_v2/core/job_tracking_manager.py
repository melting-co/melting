"""
JobTrackingManager - V2

Manages user's job pipeline: tracking, status workflow, interviews, offers, activities.

V2 Design:
- Clean separation from entity ops (company_manager handles job entities)
- Status workflow: saved -> applied -> interviewing -> offer/rejected/withdrawn
- All status changes create activity records
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.dao.job_tracking_dao import JOB_STATUSES, job_tracking_dao
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.infra.logging import app_logger


class JobTrackingManager:
    """
    Business logic for job pipeline operations.

    Handles:
    - Job tracking (add/remove from pipeline)
    - Status workflow with validation
    - Interview scheduling
    - Offer tracking
    - Activity timeline
    """

    # =========================================================================
    # JOB TRACKING
    # =========================================================================

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Add job to user's pipeline.

        Args:
            user_id: User UUID
            job_id: Job UUID
            notes: Optional initial notes

        Returns:
            Tracking record dict

        Raises:
            ResourceNotFoundException: Job not found
        """
        # Verify job exists
        job = await companies_dao.get_job(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        # Create or update tracking (idempotent)
        tracking = await job_tracking_dao.track_job(
            user_id=user_id,
            job_id=job_id,
            status="saved",
            notes=notes,
        )

        # Create activity for tracking
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="tracked",
            title="Job added to pipeline",
        )

        app_logger.info(f"Job tracked: {job_id} for user {user_id}")

        return self._tracking_to_dict(tracking)

    async def untrack_job(
        self,
        user_id: str,
        job_id: str,
    ) -> bool:
        """
        Remove job from user's pipeline.

        Returns:
            True if removed, False if not tracked
        """
        result = await job_tracking_dao.untrack_job(user_id, job_id)

        if result:
            app_logger.info(f"Job untracked: {job_id} for user {user_id}")

        return result

    async def get_tracked_job(
        self,
        user_id: str,
        job_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get full tracked job data for the Job Page.

        Returns job data + tracking info + company + activities.
        """
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)

        if not tracking:
            return None

        # Get full job details
        job = await companies_dao.get_job(job_id)
        if not job:
            return None

        # Get company info
        company = await companies_dao.get_by_id(job.company_id)

        # Get activities/timeline for this job
        activities = await job_tracking_dao.get_activities(user_id, job_id, limit=50)

        # Build the full response matching frontend FullTrackedJob type
        return {
            # Job fields
            "id": job.id,
            "company_id": job.company_id,
            "title": job.title,
            "location": job.location,
            "department": job.department,
            "seniority": job.seniority,
            "employment_type": job.employment_type,
            "remote_policy": job.remote_policy,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "salary_currency": job.salary_currency,
            "application_url": job.application_url,
            "source": job.source,
            "external_id": job.external_id,
            "is_active": job.is_active,
            "posted_at": job.posted_at.isoformat() if job.posted_at else None,
            "discovered_at": job.discovered_at.isoformat() if job.discovered_at else None,
            "enrichment": job.enrichment,
            "enrichment_status": job.enrichment_status,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "updated_at": job.updated_at.isoformat() if job.updated_at else None,
            # Tracking object
            "tracking": {
                "status": tracking.status,
                "applied_at": tracking.applied_at.isoformat() if tracking.applied_at else None,
                "interview_date": tracking.interview_date.isoformat() if tracking.interview_date else None,
                "notes": tracking.notes,
                "offer_details": tracking.offer,
                "created_at": tracking.created_at.isoformat() if tracking.created_at else None,
                "updated_at": tracking.updated_at.isoformat() if tracking.updated_at else None,
            },
            # Company info
            "company": {
                "id": company.id,
                "name": company.name,
                "domain": company.domain,
                "logo_url": company.logo_url,
            } if company else None,
            # Activities timeline
            "activities": [self._activity_to_dict(a) for a in activities],
            # Interviews (extracted from activities for convenience)
            "interviews": [],  # TODO: Add when interview model is implemented
        }

    # =========================================================================
    # STATUS UPDATES
    # =========================================================================

    async def update_status(
        self,
        user_id: str,
        job_id: str,
        status: str,
    ) -> Dict[str, Any]:
        """
        Update job status with validation.

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: New status (saved/applied/interviewing/offer/rejected/withdrawn)

        Returns:
            Updated tracking record

        Raises:
            ValidationException: Invalid status or job not tracked
        """
        # Validate status
        if status not in JOB_STATUSES:
            raise ValidationException(
                f"Invalid status '{status}'. Valid: {', '.join(sorted(JOB_STATUSES))}"
            )

        # Get current tracking
        current = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not current:
            raise ValidationException("Job not tracked")

        old_status = current.status

        # Build update kwargs
        update_kwargs: Dict[str, Any] = {"status": status}

        # Set applied_at timestamp when moving to 'applied'
        if status == "applied" and old_status != "applied":
            update_kwargs["applied_at"] = datetime.now(timezone.utc)

        # Update tracking
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            **update_kwargs,
        )

        # Create activity for status change
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="status_change",
            title=f"Status changed to {status}",
            metadata={"from_status": old_status, "to_status": status},
        )

        app_logger.info(f"Job status updated: {job_id} {old_status} -> {status}")

        return self._tracking_to_dict(tracking)

    async def update_notes(
        self,
        user_id: str,
        job_id: str,
        notes: str,
    ) -> Dict[str, Any]:
        """Update job notes."""
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            notes=notes,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        return self._tracking_to_dict(tracking)

    # =========================================================================
    # INTERVIEWS
    # =========================================================================

    async def schedule_interview(
        self,
        user_id: str,
        job_id: str,
        interview_date: datetime,
        interview_type: Optional[str] = None,
        interviewer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Schedule interview and set status to 'interviewing'.

        Args:
            user_id: User UUID
            job_id: Job UUID
            interview_date: Interview datetime
            interview_type: Type (phone_screen/onsite/etc)
            interviewer: Interviewer name

        Returns:
            Updated tracking record
        """
        # Update tracking
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            status="interviewing",
            interview_date=interview_date,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        # Create activity
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="interview_scheduled",
            title=f"Interview scheduled: {interview_type or 'Interview'}",
            occurred_at=interview_date,
            metadata={
                "interview_type": interview_type,
                "interviewer": interviewer,
                "scheduled_for": interview_date.isoformat(),
            },
        )

        app_logger.info(f"Interview scheduled: {job_id} for {interview_date}")

        return self._tracking_to_dict(tracking)

    async def complete_interview(
        self,
        user_id: str,
        job_id: str,
        outcome: str,
        notes: Optional[str] = None,
    ) -> None:
        """
        Record interview outcome.

        Args:
            user_id: User UUID
            job_id: Job UUID
            outcome: Interview outcome (positive/negative/neutral)
            notes: Optional notes
        """
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="interview_completed",
            title=f"Interview completed: {outcome}",
            notes=notes,
            metadata={"outcome": outcome},
        )

        app_logger.info(f"Interview completed: {job_id} outcome={outcome}")

    async def get_upcoming_interviews(
        self,
        user_id: str,
        days_ahead: int = 7,
    ) -> List[Dict[str, Any]]:
        """Get interviews scheduled in next N days."""
        rows = await job_tracking_dao.get_upcoming_interviews(user_id, days_ahead)
        return rows

    # =========================================================================
    # OFFERS
    # =========================================================================

    async def record_offer(
        self,
        user_id: str,
        job_id: str,
        salary: Optional[int] = None,
        equity: Optional[str] = None,
        bonus: Optional[int] = None,
        deadline: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Record offer details and set status to 'offer'.

        Returns:
            Updated tracking record with offer JSONB
        """
        offer_data = {}
        if salary is not None:
            offer_data["salary"] = salary
        if equity is not None:
            offer_data["equity"] = equity
        if bonus is not None:
            offer_data["bonus"] = bonus
        if deadline is not None:
            offer_data["deadline"] = deadline.isoformat()

        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            status="offer",
            offer=offer_data,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        # Create activity
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="offer_received",
            title="Offer received",
            metadata=offer_data,
        )

        app_logger.info(f"Offer recorded: {job_id}")

        return self._tracking_to_dict(tracking)

    async def accept_offer(
        self,
        user_id: str,
        job_id: str,
        start_date: Optional[datetime] = None,
    ) -> None:
        """Record offer acceptance."""
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="offer_accepted",
            title="Offer accepted",
            metadata={"start_date": start_date.isoformat() if start_date else None},
        )

        app_logger.info(f"Offer accepted: {job_id}")

    async def decline_offer(
        self,
        user_id: str,
        job_id: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Decline offer and set status to 'withdrawn'."""
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            status="withdrawn",
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="offer_declined",
            title="Offer declined",
            notes=reason,
            metadata={"reason": reason},
        )

        app_logger.info(f"Offer declined: {job_id}")

        return self._tracking_to_dict(tracking)

    # =========================================================================
    # PIPELINE QUERIES
    # =========================================================================

    async def get_tracked_jobs(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Get tracked jobs with job/company details."""
        return await job_tracking_dao.get_tracked_jobs(
            user_id=user_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset,
        )

    async def get_status_counts(self, user_id: str) -> Dict[str, int]:
        """Get counts by status."""
        return await job_tracking_dao.get_tracked_jobs_count_by_status(user_id)

    # =========================================================================
    # ACTIVITIES
    # =========================================================================

    async def add_activity(
        self,
        user_id: str,
        job_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        contact_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Add custom activity to job timeline."""
        activity = await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type=activity_type,
            title=title,
            notes=notes,
            contact_id=contact_id,
            metadata=metadata,
        )

        return self._activity_to_dict(activity)

    async def get_timeline(
        self,
        user_id: str,
        job_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get job's activity timeline sorted by occurred_at DESC."""
        activities = await job_tracking_dao.get_activities(user_id, job_id, limit)
        return [self._activity_to_dict(a) for a in activities]

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get recent activities across all jobs with job_title, company_name."""
        return await job_tracking_dao.get_recent_activities(user_id, limit)

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _tracking_to_dict(self, tracking) -> Dict[str, Any]:
        """Convert tracking model to dict."""
        return {
            "user_id": tracking.user_id,
            "job_id": tracking.job_id,
            "status": tracking.status,
            "applied_at": tracking.applied_at,
            "interview_date": tracking.interview_date,
            "notes": tracking.notes,
            "offer": tracking.offer,
            "created_at": tracking.created_at,
            "updated_at": tracking.updated_at,
        }

    def _activity_to_dict(self, activity) -> Dict[str, Any]:
        """Convert activity model to dict."""
        return {
            "id": activity.id,
            "user_id": activity.user_id,
            "job_id": activity.job_id,
            "contact_id": activity.contact_id,
            "activity_type": activity.activity_type,
            "title": activity.title,
            "notes": activity.notes,
            "metadata": activity.metadata,
            "occurred_at": activity.occurred_at.isoformat() if activity.occurred_at else None,
            "created_at": activity.created_at.isoformat() if activity.created_at else None,
        }


# Singleton instance
job_tracking_manager = JobTrackingManager()
