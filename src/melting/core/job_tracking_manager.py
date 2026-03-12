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
from melting.core.dao.interview_dao import interview_dao
from melting.core.dao.job_tracking_dao import JOB_STATUSES, job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.jobs import (
    FullTrackedJob,
    JobActivityResponse,
    JobTrackingResponse,
    TrackedJobsResponse,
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

    async def update_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> JobTrackingResponse:
        if status is None and notes is None:
            raise ValidationException("At least one of status or notes must be provided")

        if status is not None:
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
                # Also update notes if provided
                if notes is not None:
                    tracking = await job_tracking_dao.update_tracking(
                        user_id=user_id,
                        job_id=job_id,
                        notes=notes,
                    )
            else:
                tracking = await job_tracking_dao.update_tracking(
                    user_id=user_id,
                    job_id=job_id,
                    status=status,
                    notes=notes,
                )

            await job_tracking_dao.create_activity(
                user_id=user_id,
                job_id=job_id,
                activity_type="status_change",
                title=f"Status changed to {status}",
                metadata={"from_status": old_status, "to_status": status},
            )

            app_logger.info(f"Job status updated: {job_id} {old_status} -> {status}")

            if status == "applied":
                try:
                    await task_manager.complete_task_by_entity(
                        user_id=user_id, type="application", job_id=job_id,
                    )
                except Exception as e:
                    app_logger.error(f"Task hook failed (update_tracking): {e}")

            if status in ("rejected", "withdrawn", "saved"):
                try:
                    interviews = await interview_dao.get_by_job(user_id, job_id)
                    for interview in interviews:
                        if interview.status in ("scheduled", "rescheduled"):
                            await interview_dao.update(user_id, interview.id, status="cancelled")
                    await task_manager.delete_tasks_by_entity(
                        user_id=user_id, type="interview", job_id=job_id,
                    )
                except Exception as e:
                    app_logger.error(f"Task hook failed (cancel interviews on status change): {e}")

            return JobTrackingResponse.from_tracking(tracking)

        # Notes-only update
        tracking = await job_tracking_dao.update_tracking(
            user_id=user_id,
            job_id=job_id,
            notes=notes,
        )

        if not tracking:
            raise ValidationException("Job not tracked")

        return JobTrackingResponse.from_tracking(tracking)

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
    ) -> TrackedJobsResponse:
        jobs = await job_tracking_dao.get_tracked_jobs(
            user_id=user_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset,
        )
        status_counts = await job_tracking_dao.get_tracked_jobs_count_by_status(user_id)

        return TrackedJobsResponse(
            jobs=jobs,
            total_count=len(jobs),
            status_counts=status_counts,
        )

    async def log_activity(
        self,
        user_id: str,
        job_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        contact_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> JobActivityResponse:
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
        """Get recent activities across all tracked jobs."""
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
