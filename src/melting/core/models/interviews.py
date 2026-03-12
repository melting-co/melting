"""
Interview Domain Models

Models for interview tracking including:
- Interview entity (database model)
- Interview response models
- Interview enums/constants
"""

from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


INTERVIEW_TYPES = {
    "phone_screen",
    "technical",
    "behavioral",
    "onsite",
    "final",
    "informational",
    "other",
}

INTERVIEW_STATUSES = {
    "scheduled",
    "completed",
    "cancelled",
    "rescheduled",
}

INTERVIEW_OUTCOMES = {
    "passed",
    "failed",
    "pending",
    "moved_forward",
}


class Interview(BaseModel):
    """Interview entity from database."""
    id: str
    user_id: str
    job_id: Optional[str] = None
    company_id: str
    contact_id: Optional[str] = None

    @field_validator('id', 'user_id', 'job_id', 'company_id', 'contact_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    scheduled_at: datetime
    duration_minutes: int = 60
    location: Optional[str] = None

    interview_type: str
    round_number: int = 1
    status: str = "scheduled"

    outcome: Optional[str] = None
    outcome_notes: Optional[str] = None

    prep_notes: Optional[str] = None
    notes: Optional[str] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InterviewResponse(BaseModel):
    """Response model for interview operations."""
    id: str
    user_id: str
    job_id: Optional[str] = None
    company_id: str
    contact_id: Optional[str] = None
    scheduled_at: str
    duration_minutes: int
    location: Optional[str] = None
    interview_type: str
    round_number: int
    status: str
    outcome: Optional[str] = None
    outcome_notes: Optional[str] = None
    prep_notes: Optional[str] = None
    notes: Optional[str] = None
    created_at: str
    updated_at: str

    @classmethod
    def from_interview(cls, interview: Interview) -> "InterviewResponse":
        """Create response from Interview entity."""
        return cls(
            id=interview.id,
            user_id=interview.user_id,
            job_id=interview.job_id,
            company_id=interview.company_id,
            contact_id=interview.contact_id,
            scheduled_at=interview.scheduled_at.isoformat(),
            duration_minutes=interview.duration_minutes,
            location=interview.location,
            interview_type=interview.interview_type,
            round_number=interview.round_number,
            status=interview.status,
            outcome=interview.outcome,
            outcome_notes=interview.outcome_notes,
            prep_notes=interview.prep_notes,
            notes=interview.notes,
            created_at=interview.created_at.isoformat(),
            updated_at=interview.updated_at.isoformat(),
        )


class InterviewListResponse(BaseModel):
    """Response model for paginated interview lists."""
    interviews: List[InterviewResponse]
    total_count: int
