"""
MCP Response Models for Sequence Tools

Slim response models that exclude only error tracking fields.
Most fields are kept as the agent needs them for sequence management.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.models.contacts import ContactTrackingResponse
from melting.core.models.sequences import SequenceResponse


class SequenceDetail(BaseModel):
    """
    Sequence details for viewing and creating sequences.

    Used by: get_sequence, create_sequence
    """

    sequence_id: str
    user_id: str
    company_id: str
    name: str
    status: str
    steps: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_sequence_response(cls, sequence: SequenceResponse) -> "SequenceDetail":
        """Create from SequenceResponse."""
        return cls(
            sequence_id=sequence.id,
            user_id=sequence.user_id,
            company_id=sequence.company_id,
            name=sequence.name,
            status=sequence.status,
            steps=sequence.steps,
            created_at=sequence.created_at,
            updated_at=sequence.updated_at,
        )


class EnrollmentSummary(BaseModel):
    """
    Enrolled contact summary.

    Used by: get_enrolled_contacts

    Excludes: error_message, error_count
    """

    contact_id: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    temperature: str
    is_starred: bool
    is_enrolled: bool
    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int
    next_step_at: Optional[datetime] = None
    draft_message_id: Optional[str] = None
    times_contacted: int
    last_contacted_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_enrolled_dict(cls, data: Dict[str, Any]) -> "EnrollmentSummary":
        """Create from enrolled contact dict (get_enrolled_contacts result).

        Note: Some fields have defaults for display purposes when NULL in DB.
        """
        return cls(
            contact_id=data["contact_id"],
            first_name=data.get("first_name"),
            last_name=data.get("last_name"),
            email=data.get("email"),
            temperature=data.get("temperature", "cold"),  # noqa: ignore principle linter
            is_starred=data.get("is_starred", False),  # noqa: ignore principle linter
            is_enrolled=data.get("is_enrolled", True),  # noqa: ignore principle linter
            sequence_id=data.get("sequence_id"),
            enrollment_status=data.get("enrollment_status"),
            current_step=data.get("current_step", 0),  # noqa: ignore principle linter
            next_step_at=data.get("next_step_at"),
            draft_message_id=data.get("draft_message_id"),
            times_contacted=data.get("times_contacted", 0),  # noqa: ignore principle linter
            last_contacted_at=data.get("last_contacted_at"),
            last_response_at=data.get("last_response_at"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )


class EnrollmentResult(BaseModel):
    """
    Result of enrollment operations.

    Used by: update_enrollment

    Excludes: error_message, error_count
    """

    contact_id: str
    temperature: str
    is_starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool
    times_contacted: int
    last_contacted_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None
    is_enrolled: bool
    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int
    next_step_at: Optional[datetime] = None
    draft_message_id: Optional[str] = None
    gmail_thread_ids: List[str]
    created_at: datetime
    updated_at: datetime
    message: str

    @classmethod
    def from_tracking_response(
        cls,
        tracking: ContactTrackingResponse,
        message: str,
    ) -> "EnrollmentResult":
        """Create from ContactTrackingResponse (excludes error_message, error_count)."""
        return cls(
            contact_id=tracking.contact_id,
            temperature=tracking.temperature,
            is_starred=tracking.is_starred,
            notes=tracking.notes,
            tags=tracking.tags,
            how_we_met=tracking.how_we_met,
            can_refer_me=tracking.can_refer_me,
            times_contacted=tracking.times_contacted,
            last_contacted_at=tracking.last_contacted_at,
            last_response_at=tracking.last_response_at,
            is_enrolled=tracking.is_enrolled,
            sequence_id=tracking.sequence_id,
            enrollment_status=tracking.enrollment_status,
            current_step=tracking.current_step,
            next_step_at=tracking.next_step_at,
            draft_message_id=tracking.draft_message_id,
            gmail_thread_ids=tracking.gmail_thread_ids,
            created_at=tracking.created_at,
            updated_at=tracking.updated_at,
            message=message,
        )


# =============================================================================
# List/Collection Result Models (for LLM output schema visibility)
# =============================================================================


class EnrolledContactListResult(BaseModel):
    """Result of listing enrolled contacts."""

    contacts: List[EnrollmentSummary]
    count: int


# =============================================================================
# Other Result Models
# =============================================================================


class SequenceNotFoundResult(BaseModel):
    """Result when sequence is not found."""

    sequence: None = None
    message: str


class SequenceErrorResult(BaseModel):
    """Error response for sequence operations."""

    error: str
