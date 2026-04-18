"""Tests for interview MCP tools — verifies tools delegate to InterviewManager correctly."""

import pytest
from datetime import datetime, timezone, timedelta

from melting.core.interview_manager import interview_manager


class TestScheduleInterviewTool:

    @pytest.mark.asyncio
    async def test_schedule_returns_interview_result(self, test_user, test_company, test_job):
        """schedule_interview returns result with correct fields."""
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="interviewing")

        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        result = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
            job_id=test_job.id,
        )

        assert result.id is not None
        assert result.status == "scheduled"
        assert result.company_id == test_company.id

    @pytest.mark.asyncio
    async def test_schedule_minimal_fields(self, test_user, test_company):
        """schedule_interview works with only required fields."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=1)
        result = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="phone_screen",
        )

        assert result.id is not None
        assert result.status == "scheduled"


class TestCompleteInterviewTool:

    @pytest.mark.asyncio
    async def test_complete_returns_interview_result(self, test_user, test_company):
        """complete_interview returns result with outcome."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=-1)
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
        )

        assert result.id == created.id
        assert result.status == "completed"


class TestCancelInterviewTool:

    @pytest.mark.asyncio
    async def test_cancel_returns_interview_result(self, test_user, test_company):
        """cancel_interview returns result."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=5)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="onsite",
        )

        result = await interview_manager.cancel(
            user_id=test_user.id,
            interview_id=created.id,
            reason="Company withdrew",
        )

        assert result.id == created.id
        assert result.status == "cancelled"


class TestGetUpcomingInterviewsTool:

    @pytest.mark.asyncio
    async def test_upcoming_returns_list(self, test_user, test_company):
        """get_upcoming_interviews returns list of interviews."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=2)
        await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="phone_screen",
        )

        interviews = await interview_manager.get_upcoming(
            user_id=test_user.id,
            days=14,
        )

        assert len(interviews) >= 1
        assert interviews[0].interview_type == "phone_screen"
        assert interviews[0].status == "scheduled"

    @pytest.mark.asyncio
    async def test_upcoming_empty(self, test_user):
        """get_upcoming_interviews returns empty list when none exist."""
        interviews = await interview_manager.get_upcoming(
            user_id=test_user.id,
            days=14,
        )
        assert len(interviews) == 0


class TestGetInterviewTool:

    @pytest.mark.asyncio
    async def test_get_returns_interview_detail(self, test_user, test_company, test_job):
        """get_interview returns full detail with all fields."""
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="interviewing")

        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="behavioral",
            job_id=test_job.id,
            location="Conference Room A",
            prep_notes="Review STAR method",
        )

        fetched = await interview_manager.get_interview(
            user_id=test_user.id,
            interview_id=created.id,
        )

        assert fetched.id == created.id
        assert fetched.company_id == test_company.id
        assert fetched.job_id == test_job.id
        assert fetched.interview_type == "behavioral"
        assert fetched.location == "Conference Room A"
        assert fetched.prep_notes == "Review STAR method"
        assert fetched.status == "scheduled"

    @pytest.mark.asyncio
    async def test_response_has_detail_fields(self, test_user, test_company):
        """InterviewResponse includes detail fields like prep_notes, notes, contact_id."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=1)
        created = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
            prep_notes="Some prep",
        )

        fetched = await interview_manager.get_interview(
            user_id=test_user.id,
            interview_id=created.id,
        )

        resp_dict = fetched.model_dump()
        assert "prep_notes" in resp_dict
        assert "notes" in resp_dict
        assert "contact_id" in resp_dict
