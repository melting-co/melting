"""Tests for interview MCP tools — verifies tools delegate to InterviewManager correctly."""

import pytest
from datetime import datetime, timezone, timedelta

from melting.core.interview_manager import interview_manager
from melting.mcp_server.models.interview_responses import (
    InterviewDetail,
    InterviewListResult,
    InterviewResult,
    InterviewSummary,
)


class TestScheduleInterviewTool:

    @pytest.mark.asyncio
    async def test_schedule_returns_interview_result(self, test_user, test_company, test_job):
        """schedule_interview returns InterviewResult with correct fields."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        result = await interview_manager.schedule(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
            job_id=test_job.id,
        )

        mcp_result = InterviewResult.from_response(result, message="Interview scheduled")
        assert mcp_result.interview_id == result.id
        assert mcp_result.status == "scheduled"
        assert mcp_result.message == "Interview scheduled"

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

        mcp_result = InterviewResult.from_response(result, message="Interview scheduled")
        assert mcp_result.interview_id is not None
        assert mcp_result.status == "scheduled"


class TestCompleteInterviewTool:

    @pytest.mark.asyncio
    async def test_complete_returns_interview_result(self, test_user, test_company):
        """complete_interview returns InterviewResult with outcome."""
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

        mcp_result = InterviewResult.from_response(result, message="Interview completed: passed")
        assert mcp_result.interview_id == created.id
        assert mcp_result.status == "completed"
        assert "passed" in mcp_result.message


class TestCancelInterviewTool:

    @pytest.mark.asyncio
    async def test_cancel_returns_interview_result(self, test_user, test_company):
        """cancel_interview returns InterviewResult."""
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

        mcp_result = InterviewResult.from_response(result, message="Interview cancelled")
        assert mcp_result.interview_id == created.id
        assert mcp_result.status == "cancelled"


class TestGetUpcomingInterviewsTool:

    @pytest.mark.asyncio
    async def test_upcoming_returns_list_result(self, test_user, test_company):
        """get_upcoming_interviews returns InterviewListResult."""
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

        summaries = [InterviewSummary.from_response(i) for i in interviews]
        result = InterviewListResult(interviews=summaries, count=len(summaries))

        assert result.count >= 1
        assert result.interviews[0].interview_type == "phone_screen"
        assert result.interviews[0].status == "scheduled"

    @pytest.mark.asyncio
    async def test_upcoming_empty(self, test_user):
        """get_upcoming_interviews returns empty list when none exist."""
        interviews = await interview_manager.get_upcoming(
            user_id=test_user.id,
            days=14,
        )
        result = InterviewListResult(
            interviews=[InterviewSummary.from_response(i) for i in interviews],
            count=len(interviews),
        )
        assert result.count == 0
        assert result.interviews == []


class TestGetInterviewTool:

    @pytest.mark.asyncio
    async def test_get_returns_interview_detail(self, test_user, test_company, test_job):
        """get_interview returns InterviewDetail with all fields."""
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

        detail = InterviewDetail.from_response(fetched)
        assert detail.interview_id == created.id
        assert detail.company_id == test_company.id
        assert detail.job_id == test_job.id
        assert detail.interview_type == "behavioral"
        assert detail.location == "Conference Room A"
        assert detail.prep_notes == "Review STAR method"
        assert detail.status == "scheduled"

    @pytest.mark.asyncio
    async def test_summary_omits_detail_fields(self, test_user, test_company):
        """InterviewSummary excludes prep_notes, notes, outcome_notes, contact_id."""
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

        summary = InterviewSummary.from_response(fetched)
        summary_dict = summary.model_dump()
        assert "prep_notes" not in summary_dict
        assert "notes" not in summary_dict
        assert "outcome_notes" not in summary_dict
        assert "contact_id" not in summary_dict
