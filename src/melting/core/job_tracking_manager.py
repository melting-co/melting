"""
JobTrackingManager - V2

Manages user's job pipeline: tracking, status workflow, interviews, offers, activities.

V2 Design:
- Clean separation from entity ops (company_manager handles job entities)
- Status workflow: saved -> applied -> interviewing -> offer/rejected/withdrawn
- All status changes create activity records
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.job_tracking_dao import JOB_STATUSES, job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.jobs import (
    FullTrackedJob,
    JobActivityResponse,
    JobTrackingResponse,
)
from melting.core.task_manager import task_manager
from melting.infra.logging import app_logger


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
    ) -> JobTrackingResponse:
        """Add job to user's pipeline."""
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

        # Task hook: create application task
        try:
            company = await companies_dao.get_by_id(job.company_id)
            company_name = company.name if company else "Unknown"
            await task_manager.create_system_task(
                user_id=user_id,
                title=f"Apply to {job.title} at {company_name}",
                type="application",
                company_id=job.company_id,
                job_id=job_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (track_job): {e}")

        return JobTrackingResponse.from_tracking(tracking)

    async def untrack_job(
        self,
        user_id: str,
        job_id: str,
    ) -> bool:
        """Remove job from user's pipeline."""
        result = await job_tracking_dao.untrack_job(user_id, job_id)

        if result:
            app_logger.info(f"Job untracked: {job_id} for user {user_id}")
            # Task hook: delete all tasks for this job
            try:
                await task_manager.delete_tasks_by_entity(user_id=user_id, job_id=job_id)
            except Exception as e:
                app_logger.error(f"Task hook failed (untrack_job): {e}")

        return result

    async def get_tracked_job(
        self,
        user_id: str,
        job_id: str,
    ) -> Optional[FullTrackedJob]:
        """Get full tracked job data for the Job Page."""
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

        return FullTrackedJob.from_job_and_tracking(
            job=job,
            tracking=tracking,
            company=company,
            activities=activities,
        )

    # =========================================================================
    # STATUS UPDATES
    # =========================================================================

    async def update_status(
        self,
        user_id: str,
        job_id: str,
        status: str,
    ) -> JobTrackingResponse:
        """Update job status with validation.

        When transitioning to 'applied', uses mark_application_submitted DAO
        to atomically set all application fields (status, applied_at,
        application_state, application_submitted_at).
        """
        if status not in JOB_STATUSES:
            raise ValidationException(
                f"Invalid status '{status}'. Valid: {', '.join(sorted(JOB_STATUSES))}"
            )

        current = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not current:
            raise ValidationException("Job not tracked")

        old_status = current.status

        if status == "applied" and old_status != "applied":
            tracking = await job_tracking_dao.mark_application_submitted(
                job_id=job_id,
                user_id=user_id,
            )
        else:
            tracking = await job_tracking_dao.update_tracking(
                user_id=user_id,
                job_id=job_id,
                status=status,
            )

        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="status_change",
            title=f"Status changed to {status}",
            metadata={"from_status": old_status, "to_status": status},
        )

        app_logger.info(f"Job status updated: {job_id} {old_status} -> {status}")

        # Task hook: auto-complete application task when applied
        if status == "applied":
            try:
                await task_manager.complete_task_by_entity(
                    user_id=user_id, type="application", job_id=job_id,
                )
            except Exception as e:
                app_logger.error(f"Task hook failed (update_status): {e}")

        return JobTrackingResponse.from_tracking(tracking)

    async def update_notes(
        self,
        user_id: str,
        job_id: str,
        notes: str,
    ) -> JobTrackingResponse:
        """Update job notes."""
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            notes=notes,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        return JobTrackingResponse.from_tracking(tracking)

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
    ) -> JobTrackingResponse:
        """Schedule interview and set status to 'interviewing'."""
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

        # Task hook: create interview task
        try:
            job = await companies_dao.get_job(job_id)
            company = await companies_dao.get_by_id(job.company_id) if job else None
            company_name = company.name if company else "Unknown"
            await task_manager.create_system_task(
                user_id=user_id,
                title=f"Prepare for interview at {company_name}",
                type="interview",
                priority="high",
                due_date=interview_date,
                company_id=job.company_id if job else None,
                job_id=job_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (schedule_interview): {e}")

        return JobTrackingResponse.from_tracking(tracking)

    async def clear_interview(
        self,
        user_id: str,
        job_id: str,
    ) -> JobTrackingResponse:
        """Clear scheduled interview and revert status to 'applied'."""
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            status="applied",
            clear_interview_date=True,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        # Create activity
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="interview_cleared",
            title="Interview cleared",
        )

        app_logger.info(f"Interview cleared: {job_id}")

        # Task hook: delete interview task
        try:
            await task_manager.delete_tasks_by_entity(
                user_id=user_id, type="interview", job_id=job_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (clear_interview): {e}")

        return JobTrackingResponse.from_tracking(tracking)

    async def complete_interview(
        self,
        user_id: str,
        job_id: str,
        outcome: str,
        notes: Optional[str] = None,
    ) -> None:
        """Record interview outcome."""
        await job_tracking_dao.create_activity(
            user_id=user_id,
            job_id=job_id,
            activity_type="interview_completed",
            title=f"Interview completed: {outcome}",
            notes=notes,
            metadata={"outcome": outcome},
        )

        app_logger.info(f"Interview completed: {job_id} outcome={outcome}")

        # Task hook: auto-complete interview task
        try:
            await task_manager.complete_task_by_entity(
                user_id=user_id, type="interview", job_id=job_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (complete_interview): {e}")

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
    ) -> JobTrackingResponse:
        """Record offer details and set status to 'offer'."""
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

        return JobTrackingResponse.from_tracking(tracking)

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
    ) -> JobTrackingResponse:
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

        return JobTrackingResponse.from_tracking(tracking)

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
    ) -> JobActivityResponse:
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

        return JobActivityResponse.from_activity(activity)

    async def get_timeline(
        self,
        user_id: str,
        job_id: str,
        limit: int = 50,
    ) -> List[JobActivityResponse]:
        """Get job's activity timeline sorted by occurred_at DESC."""
        activities = await job_tracking_dao.get_activities(user_id, job_id, limit)
        return [JobActivityResponse.from_activity(a) for a in activities]

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get recent activities across all jobs with job_title, company_name."""
        return await job_tracking_dao.get_recent_activities(user_id, limit)

    async def get_application_snapshot(
        self,
        user_id: str,
        job_id: str,
    ) -> Dict[str, Any]:
        """Get read-only snapshot of a submitted/draft application."""
        tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
        if not tracking:
            raise ResourceNotFoundException("Job not tracked")

        draft = await job_tracking_dao.get_application_draft(job_id, user_id)
        if not draft:
            raise ResourceNotFoundException("No application draft found")

        job = await companies_dao.get_job(job_id)
        company = await companies_dao.get_by_id(job.company_id) if job else None

        fields = self._parse_draft_fields(draft)

        documents: Dict[str, Any] = {"cover_letter": None}

        cl_data = (draft.get("documents") or {}).get("cover_letter")
        if cl_data and cl_data.get("text"):
            documents["cover_letter"] = {
                "text": cl_data["text"],
                "generated_at": cl_data.get("generated_at"),
            }

        return {
            "job_id": job_id,
            "job_title": job.title if job else None,
            "company_name": company.name if company else None,
            "status": tracking.status,
            "applied_at": tracking.applied_at.isoformat() if tracking.applied_at else None,
            "submitted_at": (
                tracking.application_submitted_at.isoformat()
                if tracking.application_submitted_at
                else None
            ),
            "form_url": tracking.form_url,
            "fields": fields,
            "documents": documents,
        }

    @staticmethod
    def _parse_draft_fields(draft: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse form fields from draft, handling both new and legacy formats."""
        fields = []

        draft_fields = draft.get("fields")
        if isinstance(draft_fields, list):
            for f in draft_fields:
                fields.append({
                    "label": f.get("label"),
                    "value": f.get("value"),
                    "type": f.get("type"),
                    "file_key": f.get("file_key"),
                })
            return fields

        fill_values = draft.get("fill_values")
        if isinstance(fill_values, dict):
            for selector, value in fill_values.items():
                fields.append({
                    "label": selector,
                    "value": value if isinstance(value, str) else str(value) if value is not None else None,
                    "type": None,
                    "file_key": None,
                })

        return fields

    # =========================================================================
    # PENDING APPLICATIONS
    # =========================================================================

    async def get_pending_applications(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get jobs with draft applications ready to submit.

        Returns simplified list for the Pipeline banner:
        - job_id, title, company_name, form_url (or application_url as fallback)
        """
        jobs = await job_tracking_dao.get_jobs_by_application_state(
            user_id=user_id,
            state="draft",
            limit=100,
        )

        # Transform to minimal response for banner
        return [
            {
                "job_id": job["job_id"],
                "title": job["title"],
                "company_name": job["company_name"],
                "form_url": job.get("form_url") or job.get("application_url"),
            }
            for job in jobs
        ]


job_tracking_manager = JobTrackingManager()
