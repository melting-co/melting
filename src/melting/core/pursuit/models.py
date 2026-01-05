"""Domain models for Company Pursuit feature."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


# =============================================================================
# Enums
# =============================================================================


class SequenceStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class SequenceTemplateType(str, Enum):
    STANDARD_OUTREACH = "standard_outreach"
    WARM_INTRODUCTION = "warm_introduction"
    POST_APPLICATION = "post_application"
    RECONNECTION = "reconnection"
    CUSTOM = "custom"


class PersonalizationLevel(str, Enum):
    FULL = "full"
    LIGHT = "light"
    TEMPLATES_ONLY = "templates_only"


class EnrollmentStatus(str, Enum):
    ACTIVE = "active"
    DRAFT_PENDING = "draft_pending"
    PAUSED = "paused"
    COMPLETED = "completed"
    RESPONDED = "responded"
    BOUNCED = "bounced"
    ERROR = "error"


class JobActivityType(str, Enum):
    STATUS_CHANGE = "status_change"
    APPLIED = "applied"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    INTERVIEW_COMPLETED = "interview_completed"
    OFFER_RECEIVED = "offer_received"
    REJECTED = "rejected"
    NOTE_ADDED = "note_added"
    FOLLOW_UP_SENT = "follow_up_sent"
    ADDED_FROM_HUNT = "added_from_hunt"


class JobPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# =============================================================================
# Sequence Models
# =============================================================================


class SequenceStep(BaseModel):
    """A single step in a sequence."""

    step_number: int
    delay_days: int
    email_type: str  # "initial", "followup_1", "final"
    use_personalization: bool = True
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class CompanySequence(BaseModel):
    """A sequence for outreach to contacts at a company."""

    id: str
    user_id: str
    company_id: str
    name: str
    template_type: SequenceTemplateType
    status: SequenceStatus
    personalization_level: PersonalizationLevel
    steps: List[SequenceStep]
    enrolled_count: int = 0
    completed_count: int = 0
    responded_count: int = 0
    pending_draft_count: int = 0
    created_at: datetime
    updated_at: datetime


class SequenceEnrollment(BaseModel):
    """A contact enrolled in a sequence."""

    id: str
    sequence_id: str
    contact_id: str
    current_step: int
    status: EnrollmentStatus
    draft_subject: Optional[str] = None
    draft_body: Optional[str] = None
    draft_generated_at: Optional[datetime] = None
    original_subject: Optional[str] = None
    context_used: Optional[Dict[str, Any]] = None
    hooks_used: Optional[List[str]] = None
    enrolled_at: datetime
    next_step_at: Optional[datetime] = None
    last_sent_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    error_count: int = 0


# =============================================================================
# Job Activity Models
# =============================================================================


class JobActivity(BaseModel):
    """An activity entry in a job's timeline."""

    id: str
    user_id: str
    job_id: str
    activity_type: JobActivityType
    details: Optional[Dict[str, Any]] = None
    created_at: datetime


# =============================================================================
# Request/Response Models (for API layer)
# =============================================================================


class CreateSequenceRequest(BaseModel):
    """Request to create a sequence."""

    template_type: SequenceTemplateType = SequenceTemplateType.STANDARD_OUTREACH
    personalization_level: PersonalizationLevel = PersonalizationLevel.LIGHT
    name: Optional[str] = None


class UpdateSequenceRequest(BaseModel):
    """Request to update sequence steps."""

    steps: List[SequenceStep]
    personalization_level: Optional[PersonalizationLevel] = None


class EnrollContactsRequest(BaseModel):
    """Request to enroll contacts in a sequence."""

    contact_ids: List[str]


class UpdateDraftRequest(BaseModel):
    """Request to update a draft."""

    subject: str
    body: str


class AddJobActivityRequest(BaseModel):
    """Request to add a job activity."""

    activity_type: JobActivityType
    details: Optional[Dict[str, Any]] = None


class UpdateJobRequest(BaseModel):
    """Request to update a tracked job."""

    status: Optional[str] = None
    priority: Optional[JobPriority] = None
    interview_date: Optional[datetime] = None
    notes: Optional[str] = None
