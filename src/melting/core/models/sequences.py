"""
Sequence Domain Models

Models for outreach sequence operations including:
- Sequence entity (database model)
- Sequence status enum
- Enrollment status enum
- EnrollmentResult / AdvanceResult return types
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

if TYPE_CHECKING:
    from melting.core.models.contacts import ContactTrackingResponse

from pydantic import BaseModel, field_validator


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Enums
# =============================================================================


class SequenceStatus(str, Enum):
    """Sequence lifecycle status."""
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class EnrollmentStatus(str, Enum):
    """Sequence enrollment status - is the contact in an active outreach sequence?"""
    DRAFT_PENDING = "draft_pending"      # Draft awaiting user approval
    AWAITING_RESPONSE = "awaiting_response"  # Sent, waiting for response or next step
    PAUSED = "paused"                    # User paused this enrollment


# =============================================================================
# Entity Models (Database)
# =============================================================================


class Sequence(BaseModel):
    """
    Outreach sequence definition.

    V2: Steps stored as JSONB array instead of separate table.
    """
    id: str
    user_id: str
    company_id: str

    @field_validator('id', 'user_id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    name: str = "Outreach Sequence"
    status: str = "draft"
    steps: List[Dict[str, Any]] = []
    final_response_window_days: int = 7

    @field_validator('steps', mode='before')
    @classmethod
    def parse_steps(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Response Models
# =============================================================================


class SequenceResponse(BaseModel):
    """Response model for sequence operations."""
    id: str
    user_id: str
    company_id: str
    name: str
    status: str
    steps: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_sequence(cls, sequence: Sequence) -> "SequenceResponse":
        """Create response from Sequence entity."""
        return cls(
            id=sequence.id,
            user_id=sequence.user_id,
            company_id=sequence.company_id,
            name=sequence.name,
            status=sequence.status,
            steps=sequence.steps,
            created_at=sequence.created_at,
            updated_at=sequence.updated_at,
        )


@dataclass
class EnrollmentResult:
    """Returned by SequenceManager.enroll_contact with step metadata."""
    tracking: "ContactTrackingResponse"
    template_id: str
    step_number: int


@dataclass
class AdvanceResult:
    """Returned by SequenceManager.advance_step with step metadata."""
    tracking: "ContactTrackingResponse"
    exhausted: bool
    template_id: Optional[str] = None
    step_number: Optional[int] = None
