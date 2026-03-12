"""MCP Response Models for Interview Tools"""

from typing import List, Optional

from pydantic import BaseModel

from melting.core.models.interviews import InterviewResponse


class InterviewSummary(BaseModel):
    """Slim interview for list views."""

    interview_id: str
    company_id: str
    job_id: Optional[str] = None
    scheduled_at: str
    interview_type: str
    round_number: int
    status: str
    location: Optional[str] = None
    duration_minutes: int
    outcome: Optional[str] = None

    @classmethod
    def from_response(cls, resp: InterviewResponse) -> "InterviewSummary":
        return cls(
            interview_id=resp.id,
            company_id=resp.company_id,
            job_id=resp.job_id,
            scheduled_at=resp.scheduled_at,
            interview_type=resp.interview_type,
            round_number=resp.round_number,
            status=resp.status,
            location=resp.location,
            duration_minutes=resp.duration_minutes,
            outcome=resp.outcome,
        )


class InterviewDetail(BaseModel):
    """Full interview details."""

    interview_id: str
    company_id: str
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    scheduled_at: str
    interview_type: str
    round_number: int
    status: str
    location: Optional[str] = None
    duration_minutes: int
    outcome: Optional[str] = None
    outcome_notes: Optional[str] = None
    prep_notes: Optional[str] = None
    notes: Optional[str] = None

    @classmethod
    def from_response(cls, resp: InterviewResponse) -> "InterviewDetail":
        return cls(
            interview_id=resp.id,
            company_id=resp.company_id,
            job_id=resp.job_id,
            contact_id=resp.contact_id,
            scheduled_at=resp.scheduled_at,
            interview_type=resp.interview_type,
            round_number=resp.round_number,
            status=resp.status,
            location=resp.location,
            duration_minutes=resp.duration_minutes,
            outcome=resp.outcome,
            outcome_notes=resp.outcome_notes,
            prep_notes=resp.prep_notes,
            notes=resp.notes,
        )


class InterviewListResult(BaseModel):
    """Result of listing interviews."""

    interviews: List[InterviewSummary]
    count: int


class InterviewResult(BaseModel):
    """Result of interview operations (schedule, complete, cancel)."""

    interview_id: str
    status: str
    message: str

    @classmethod
    def from_response(
        cls, resp: InterviewResponse, message: str
    ) -> "InterviewResult":
        return cls(
            interview_id=resp.id,
            status=resp.status,
            message=message,
        )
