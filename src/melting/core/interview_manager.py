"""InterviewManager - business logic for interview scheduling and tracking."""

from datetime import datetime
from typing import List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.interview_dao import interview_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.events import (
    InterviewCancelled,
    InterviewCompleted,
    InterviewScheduled,
    event_bus,
)
from melting.core.exceptions import (
    DataIntegrityException,
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.models.enums import INTERVIEW_OUTCOMES, INTERVIEW_TYPES
from melting.core.models.schemas import InterviewListResponse, InterviewResponse
from melting.infra.logging import app_logger


class InterviewManager:

    async def schedule(
        self,
        user_id: str,
        company_id: str,
        scheduled_at: datetime,
        interview_type: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        duration_minutes: int = 60,
        location: Optional[str] = None,
        round_number: int = 1,
        prep_notes: Optional[str] = None,
    ) -> InterviewResponse:
        """Schedule a new interview."""
        if interview_type not in INTERVIEW_TYPES:
            raise ValidationException(
                f"Invalid interview type: {interview_type}. "
                f"Must be one of: {', '.join(sorted(INTERVIEW_TYPES))}"
            )

        # Guard: only allow scheduling for jobs already in interviewing status
        if job_id:
            tracking = await job_tracking_dao.get_tracked_job(user_id, job_id)
            if not tracking:
                raise ResourceNotFoundException(f"Job {job_id} is not tracked")
            if tracking.status != "interviewing":
                raise ValidationException(
                    f"Cannot schedule interview: job status is '{tracking.status}', "
                    f"must be 'interviewing'"
                )

        interview = await interview_dao.create(
            user_id=user_id,
            company_id=company_id,
            job_id=job_id,
            contact_id=contact_id,
            scheduled_at=scheduled_at,
            interview_type=interview_type,
            duration_minutes=duration_minutes,
            location=location,
            round_number=round_number,
            prep_notes=prep_notes,
        )

        # Event: triggers task creation via event bus
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise DataIntegrityException(f"Company {company_id} not found")
        company_name = company.name
        await event_bus.emit(InterviewScheduled(
            user_id=user_id,
            interview_id=interview.id,
            company_id=company_id,
            company_name=company_name,
            job_id=job_id,
            scheduled_at=scheduled_at,
        ))

        app_logger.info(f"Interview scheduled: {interview.id} for user {user_id}")
        return InterviewResponse.from_interview(interview)

    async def reschedule(
        self,
        user_id: str,
        interview_id: str,
        new_scheduled_at: datetime,
        new_location: Optional[str] = None,
    ) -> InterviewResponse:
        """Reschedule an existing interview."""
        existing = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not existing:
            raise ResourceNotFoundException("Interview not found")

        kwargs = {
            "scheduled_at": new_scheduled_at,
            "status": "rescheduled",
        }
        if new_location is not None:
            kwargs["location"] = new_location

        updated = await interview_dao.update(
            user_id=user_id,
            interview_id=interview_id,
            **kwargs,
        )

        app_logger.info(f"Interview rescheduled: {interview_id}")
        return InterviewResponse.from_interview(updated)

    async def complete(
        self,
        user_id: str,
        interview_id: str,
        outcome: str,
        outcome_notes: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> InterviewResponse:
        """Complete an interview with outcome."""
        existing = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not existing:
            raise ResourceNotFoundException("Interview not found")

        if existing.status == "completed":
            raise ValidationException("Interview already completed")

        if outcome not in INTERVIEW_OUTCOMES:
            raise ValidationException(
                f"Invalid outcome: {outcome}. "
                f"Must be one of: {', '.join(sorted(INTERVIEW_OUTCOMES))}"
            )

        kwargs = {
            "status": "completed",
            "outcome": outcome,
        }
        if outcome_notes is not None:
            kwargs["outcome_notes"] = outcome_notes
        if notes is not None:
            kwargs["notes"] = notes

        updated = await interview_dao.update(
            user_id=user_id,
            interview_id=interview_id,
            **kwargs,
        )

        # Event: triggers task completion via event bus
        await event_bus.emit(InterviewCompleted(
            user_id=user_id,
            interview_id=interview_id,
            job_id=existing.job_id,
        ))

        app_logger.info(f"Interview completed: {interview_id} outcome={outcome}")
        return InterviewResponse.from_interview(updated)

    async def cancel(
        self,
        user_id: str,
        interview_id: str,
        reason: Optional[str] = None,
    ) -> InterviewResponse:
        existing = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not existing:
            raise ResourceNotFoundException("Interview not found")

        kwargs = {"status": "cancelled"}
        if reason is not None:
            kwargs["notes"] = reason

        updated = await interview_dao.update(
            user_id=user_id,
            interview_id=interview_id,
            **kwargs,
        )

        # Event: triggers task cleanup via event bus
        await event_bus.emit(InterviewCancelled(
            user_id=user_id,
            interview_id=interview_id,
            job_id=existing.job_id,
        ))

        app_logger.info(f"Interview cancelled: {interview_id}")
        return InterviewResponse.from_interview(updated)

    async def cancel_all_for_job(
        self,
        user_id: str,
        job_id: str,
    ) -> None:
        """Cancel all scheduled/rescheduled interviews for a job."""
        interviews = await interview_dao.get_by_job(user_id, job_id)
        for interview in interviews:
            if interview.status in ("scheduled", "rescheduled"):
                await self.cancel(user_id=user_id, interview_id=interview.id)

    async def update(
        self,
        user_id: str,
        interview_id: str,
        scheduled_at: Optional[datetime] = None,
        duration_minutes: Optional[int] = None,
        location: Optional[str] = None,
        prep_notes: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> InterviewResponse:
        """General update for interview fields. Sets status to 'rescheduled' if scheduled_at changes."""
        existing = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not existing:
            raise ResourceNotFoundException("Interview not found")

        kwargs = {}
        if scheduled_at is not None:
            kwargs["scheduled_at"] = scheduled_at
            kwargs["status"] = "rescheduled"
        if duration_minutes is not None:
            kwargs["duration_minutes"] = duration_minutes
        if location is not None:
            kwargs["location"] = location
        if prep_notes is not None:
            kwargs["prep_notes"] = prep_notes
        if notes is not None:
            kwargs["notes"] = notes

        updated = await interview_dao.update(
            user_id=user_id,
            interview_id=interview_id,
            **kwargs,
        )

        return InterviewResponse.from_interview(updated)

    async def update_notes(
        self,
        user_id: str,
        interview_id: str,
        prep_notes: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> InterviewResponse:
        """Update interview prep_notes and/or notes."""
        existing = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not existing:
            raise ResourceNotFoundException("Interview not found")

        kwargs = {}
        if prep_notes is not None:
            kwargs["prep_notes"] = prep_notes
        if notes is not None:
            kwargs["notes"] = notes

        updated = await interview_dao.update(
            user_id=user_id,
            interview_id=interview_id,
            **kwargs,
        )

        return InterviewResponse.from_interview(updated)

    async def get_interview(
        self,
        user_id: str,
        interview_id: str,
    ) -> InterviewResponse:
        """Get a single interview. Raises ResourceNotFoundException if not found."""
        interview = await interview_dao.get(user_id, interview_id)  # noqa: ignore principle linter
        if not interview:
            raise ResourceNotFoundException("Interview not found")

        return InterviewResponse.from_interview(interview)

    async def get_upcoming(
        self,
        user_id: str,
        days: int = 14,
        limit: int = 20,
    ) -> List[InterviewResponse]:
        """Get upcoming interviews within N days."""
        interviews = await interview_dao.get_upcoming(user_id, days=days, limit=limit)
        return [InterviewResponse.from_interview(i) for i in interviews]

    async def get_by_job(
        self,
        user_id: str,
        job_id: str,
    ) -> List[InterviewResponse]:
        """Get all interviews for a specific job."""
        interviews = await interview_dao.get_by_job(user_id, job_id)
        return [InterviewResponse.from_interview(i) for i in interviews]

    async def get_by_company(
        self,
        user_id: str,
        company_id: str,
    ) -> List[InterviewResponse]:
        """Get all interviews for a specific company."""
        interviews = await interview_dao.get_by_company(user_id, company_id)
        return [InterviewResponse.from_interview(i) for i in interviews]

    async def get_history(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> InterviewListResponse:
        """Get paginated interview history with total count."""
        interviews, total = await interview_dao.get_by_user(
            user_id, limit=limit, offset=offset
        )
        return InterviewListResponse(
            interviews=[InterviewResponse.from_interview(i) for i in interviews],
            total_count=total,
        )


interview_manager = InterviewManager()
