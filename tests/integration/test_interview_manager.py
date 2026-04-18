"""Tests for InterviewManager - business logic for interview operations."""

import pytest
from datetime import datetime, timezone, timedelta

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.interview_manager import interview_manager


class TestScheduleInterview:

    @pytest.mark.asyncio
    async def test_schedule_interview(self, test_user, test_company, test_job):
        """Test scheduling an interview with valid data."""
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="interviewing")

        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        result = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
            job_id=test_job.id,
            duration_minutes=90,
            location="https://zoom.us/j/123",
            round_number=1,
            prep_notes="Review algorithms",
        )

        assert result.id is not None
        assert result.company_id == test_company.id
        assert result.job_id == test_job.id
        assert result.interview_type == "technical"
        assert result.status == "scheduled"
        assert result.duration_minutes == 90

    @pytest.mark.asyncio
    async def test_schedule_interview_invalid_type(self, test_user, test_company):
        """Test scheduling with invalid interview type raises ValidationException."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        with pytest.raises(ValidationException):
            await interview_manager.schedule(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=scheduled,
                interview_type="invalid_type",
            )

    @pytest.mark.asyncio
    async def test_schedule_rejects_non_interviewing_status(self, test_user, test_company, test_job):
        """Test scheduling raises ValidationException when job status is not 'interviewing'."""
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="saved")

        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        with pytest.raises(ValidationException, match="must be 'interviewing'"):
            await interview_manager.schedule(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=scheduled,
                interview_type="technical",
                job_id=test_job.id,
            )

    @pytest.mark.asyncio
    async def test_schedule_rejects_untracked_job(self, test_user, test_company, test_job):
        """Test scheduling raises ResourceNotFoundException when job is not tracked."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        with pytest.raises(ResourceNotFoundException, match="not tracked"):
            await interview_manager.schedule(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=scheduled,
                interview_type="technical",
                job_id=test_job.id,
            )

    @pytest.mark.asyncio
    async def test_schedule_informational_no_job(self, test_user, test_company):
        """Test scheduling informational interview without a job."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=1)
        result = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="informational",
        )

        assert result.job_id is None
        assert result.interview_type == "informational"


class TestRescheduleInterview:

    @pytest.mark.asyncio
    async def test_reschedule(self, test_user, test_company):
        """Test rescheduling an interview."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        new_time = datetime.now(timezone.utc) + timedelta(days=5)
        result = await interview_manager.reschedule(
            user_id=test_user.id,
            interview_id=created.id,
            new_scheduled_at=new_time,
        )

        assert result.status == "rescheduled"

    @pytest.mark.asyncio
    async def test_reschedule_not_found(self, test_user):
        """Test rescheduling non-existent interview raises ResourceNotFoundException."""
        new_time = datetime.now(timezone.utc) + timedelta(days=5)
        with pytest.raises(ResourceNotFoundException):
            await interview_manager.reschedule(
                user_id=test_user.id,
                interview_id="00000000-0000-0000-0000-000000000000",
                new_scheduled_at=new_time,
            )


class TestCompleteInterview:

    @pytest.mark.asyncio
    async def test_complete(self, test_user, test_company):
        """Test completing an interview with outcome."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        result = await interview_manager.complete(
            user_id=test_user.id,
            interview_id=created.id,
            outcome="passed",
            outcome_notes="Strong performance",
            notes="Discussed system design",
        )

        assert result.status == "completed"
        assert result.outcome == "passed"
        assert result.outcome_notes == "Strong performance"

    @pytest.mark.asyncio
    async def test_complete_invalid_outcome(self, test_user, test_company):
        """Test completing with invalid outcome raises ValidationException."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        with pytest.raises(ValidationException):
            await interview_manager.complete(
                user_id=test_user.id,
                interview_id=created.id,
                outcome="invalid_outcome",
            )

    @pytest.mark.asyncio
    async def test_complete_already_completed(self, test_user, test_company):
        """Test completing an already-completed interview raises ValidationException."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        await interview_manager.complete(
            user_id=test_user.id,
            interview_id=created.id,
            outcome="passed",
        )

        with pytest.raises(ValidationException):
            await interview_manager.complete(
                user_id=test_user.id,
                interview_id=created.id,
                outcome="failed",
            )


class TestCancelInterview:

    @pytest.mark.asyncio
    async def test_cancel(self, test_user, test_company):
        """Test cancelling an interview."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        result = await interview_manager.cancel(
            user_id=test_user.id,
            interview_id=created.id,
            reason="Company cancelled",
        )

        assert result.status == "cancelled"
        assert result.notes == "Company cancelled"


class TestGetInterview:

    @pytest.mark.asyncio
    async def test_get_interview(self, test_user, test_company):
        """Test getting a single interview."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="phone_screen",
        )

        result = await interview_manager.get_interview(
            user_id=test_user.id,
            interview_id=created.id,
        )

        assert result.id == created.id
        assert result.interview_type == "phone_screen"

    @pytest.mark.asyncio
    async def test_get_interview_not_found(self, test_user):
        """Test getting non-existent interview raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await interview_manager.get_interview(
                user_id=test_user.id,
                interview_id="00000000-0000-0000-0000-000000000000",
            )


class TestInterviewQueries:

    @pytest.mark.asyncio
    async def test_get_upcoming(self, test_user, test_company):
        """Test getting upcoming interviews."""
        now = datetime.now(timezone.utc)
        await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=now + timedelta(days=3),
            interview_type="technical",
        )

        upcoming = await interview_manager.get_upcoming(
            user_id=test_user.id,
            days=7,
        )

        assert len(upcoming) >= 1

    @pytest.mark.asyncio
    async def test_get_by_job(self, test_user, test_company, test_job):
        """Test getting interviews by job."""
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="interviewing")

        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            job_id=test_job.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        results = await interview_manager.get_by_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_get_by_company(self, test_user, test_company):
        """Test getting interviews by company."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="informational",
        )

        results = await interview_manager.get_by_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_get_history(self, test_user, test_company):
        """Test getting interview history with pagination."""
        base_time = datetime.now(timezone.utc) + timedelta(days=1)
        for i in range(3):
            await interview_manager.schedule(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=base_time + timedelta(days=i),
                interview_type="technical",
            )

        result = await interview_manager.get_history(
            user_id=test_user.id,
            limit=2,
        )

        assert len(result.interviews) == 2
        assert result.total_count == 3


class TestUpdateNotes:

    @pytest.mark.asyncio
    async def test_update_notes(self, test_user, test_company):
        """Test updating interview notes."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        result = await interview_manager.update_notes(
            user_id=test_user.id,
            interview_id=created.id,
            prep_notes="Study distributed systems",
            notes="General notes here",
        )

        assert result.prep_notes == "Study distributed systems"
        assert result.notes == "General notes here"
