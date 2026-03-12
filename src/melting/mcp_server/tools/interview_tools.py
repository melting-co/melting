"""MCP Tools for Interview Operations"""

from datetime import datetime
from typing import Annotated, Literal, Optional

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.interview_manager import interview_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.interview_responses import (
    InterviewDetail,
    InterviewListResult,
    InterviewResult,
    InterviewSummary,
)

InterviewType = Literal[
    "phone_screen", "technical", "behavioral", "onsite", "final", "informational", "other"
]
InterviewOutcome = Literal["passed", "failed", "pending", "moved_forward"]


@mcp.tool
async def schedule_interview(
    company_id: Annotated[str, Field(description="UUID of the company")],
    scheduled_at: Annotated[str, Field(description="Interview date/time in ISO format (e.g., '2025-01-15T10:00:00')")],
    interview_type: Annotated[InterviewType, Field(description="Type: phone_screen, technical, behavioral, onsite, final, informational, other")],
    job_id: Annotated[Optional[str], Field(description="UUID of the tracked job (if applicable)")] = None,
    contact_id: Annotated[Optional[str], Field(description="UUID of the interviewer contact")] = None,
    duration_minutes: Annotated[int, Field(description="Duration in minutes", ge=15, le=480)] = 60,
    location: Annotated[Optional[str], Field(description="Location or video call link")] = None,
    round_number: Annotated[int, Field(description="Interview round number", ge=1)] = 1,
    prep_notes: Annotated[Optional[str], Field(description="Preparation notes")] = None,
    user_id: str = Depends(get_current_user_id),
) -> InterviewResult:
    """
    Schedule a new interview.

    Use this when you learn about an upcoming interview. Provide the company,
    date/time, and interview type at minimum. Link to a specific job and
    interviewer contact if known.
    """
    parsed_at = datetime.fromisoformat(scheduled_at)

    result = await interview_manager.schedule(
        user_id=user_id,
        company_id=company_id,
        scheduled_at=parsed_at,
        interview_type=interview_type,
        job_id=job_id,
        contact_id=contact_id,
        duration_minutes=duration_minutes,
        location=location,
        round_number=round_number,
        prep_notes=prep_notes,
    )

    return InterviewResult.from_response(result, message="Interview scheduled")


@mcp.tool
async def complete_interview(
    interview_id: Annotated[str, Field(description="UUID of the interview")],
    outcome: Annotated[InterviewOutcome, Field(description="Outcome: passed, failed, pending, moved_forward")],
    outcome_notes: Annotated[Optional[str], Field(description="Notes about the outcome")] = None,
    notes: Annotated[Optional[str], Field(description="General interview notes")] = None,
    user_id: str = Depends(get_current_user_id),
) -> InterviewResult:
    """
    Complete an interview with outcome.

    Call this after an interview is done to record the result.
    Use 'moved_forward' when advancing to the next round.
    """
    result = await interview_manager.complete(
        user_id=user_id,
        interview_id=interview_id,
        outcome=outcome,
        outcome_notes=outcome_notes,
        notes=notes,
    )

    return InterviewResult.from_response(result, message=f"Interview completed: {outcome}")


@mcp.tool
async def cancel_interview(
    interview_id: Annotated[str, Field(description="UUID of the interview")],
    reason: Annotated[Optional[str], Field(description="Reason for cancellation")] = None,
    user_id: str = Depends(get_current_user_id),
) -> InterviewResult:
    """Cancel a scheduled interview."""
    result = await interview_manager.cancel(
        user_id=user_id,
        interview_id=interview_id,
        reason=reason,
    )

    return InterviewResult.from_response(result, message="Interview cancelled")


@mcp.tool
async def get_upcoming_interviews(
    days: Annotated[int, Field(description="Look ahead period in days", ge=1, le=90)] = 14,
    user_id: str = Depends(get_current_user_id),
) -> InterviewListResult:
    """
    Get upcoming interviews within N days.

    Returns interviews sorted by date (soonest first).
    Default: next 14 days.
    """
    interviews = await interview_manager.get_upcoming(
        user_id=user_id,
        days=days,
    )
    summaries = [InterviewSummary.from_response(i) for i in interviews]
    return InterviewListResult(interviews=summaries, count=len(summaries))


@mcp.tool
async def get_interview(
    interview_id: Annotated[str, Field(description="UUID of the interview")],
    user_id: str = Depends(get_current_user_id),
) -> InterviewDetail:
    """Get detailed information about a specific interview."""
    result = await interview_manager.get_interview(
        user_id=user_id,
        interview_id=interview_id,
    )
    return InterviewDetail.from_response(result)
