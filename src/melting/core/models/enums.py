"""
Model Enums

All enum types used across the application.
"""

from enum import Enum

__all__ = [
    "JobTrackingStatus",
    "ApplicationState",
    "ContactTemperature",
    "CompanyInterestLevel",
    "SequenceStatus",
    "EnrollmentStatus",
    "MessageStatus",
    "MessageDirection",
    "MessageChannel",
    "TaskType",
    "TaskStatus",
    "TaskPriority",
    "INTERVIEW_TYPES",
    "INTERVIEW_STATUSES",
    "INTERVIEW_OUTCOMES",
    "VALID_SENIORITY_LEVELS",
    "VALID_REMOTE_PREFERENCES",
    "VALID_TONES",
    "VALID_COMPANY_STAGES",
    "VALID_COMPANY_SIZES",
    "VALID_GENDERS",
    "VALID_RACE_ETHNICITIES",
    "VALID_VETERAN_STATUSES",
    "VALID_DISABILITY_STATUSES",
    "VALID_WORK_AUTHORIZATIONS",
]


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


VALID_SENIORITY_LEVELS = {"junior", "mid", "senior", "staff", "principal", "director", "vp", "c-level"}
VALID_REMOTE_PREFERENCES = {"remote", "hybrid", "onsite", "flexible"}
VALID_TONES = {"professional", "casual", "friendly"}
VALID_COMPANY_STAGES = {"pre-seed", "seed", "series_a", "series_b", "series_c", "growth", "public"}
VALID_COMPANY_SIZES = {"1-10", "11-50", "51-200", "201-1000", "1000+"}
VALID_GENDERS = {"male", "female", "non_binary", "prefer_not_to_say", "other"}
VALID_RACE_ETHNICITIES = {
    "hispanic_latino", "white", "black_african_american", "asian",
    "native_american", "pacific_islander", "two_or_more", "prefer_not_to_say",
}
VALID_VETERAN_STATUSES = {"veteran", "not_veteran", "prefer_not_to_say"}
VALID_DISABILITY_STATUSES = {"yes", "no", "prefer_not_to_say"}
VALID_WORK_AUTHORIZATIONS = {"us_citizen", "permanent_resident", "require_sponsorship", "have_visa", "other"}


class JobTrackingStatus(str, Enum):
    """Job application pipeline status."""
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class ApplicationState(str, Enum):
    """Application automation state machine.

    State transitions:
    - null → draft: fill_and_save() called
    - draft → submitted: Extension reports success
    - draft → failed: Extension reports failure
    - failed → draft: Retry with fill_and_save()
    """
    DRAFT = "draft"
    SUBMITTED = "submitted"
    FAILED = "failed"


class ContactTemperature(str, Enum):
    """Relationship warmth - how well do we know this person?"""
    COLD = "cold"
    WARM = "warm"
    HOT = "hot"


class CompanyInterestLevel(str, Enum):
    """User's interest level in a company."""
    INTERESTED = "interested"
    PRIORITY = "priority"
    PAUSED = "paused"
    NOT_INTERESTED = "not_interested"


class SequenceStatus(str, Enum):
    """Sequence lifecycle status."""
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class EnrollmentStatus(str, Enum):
    """Sequence enrollment status - is the contact in an active outreach sequence?"""
    DRAFT_PENDING = "draft_pending"
    AWAITING_RESPONSE = "awaiting_response"
    PAUSED = "paused"


class MessageStatus(str, Enum):
    """Outreach message status."""
    DRAFT = "draft"
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    REPLIED = "replied"
    BOUNCED = "bounced"
    FAILED = "failed"


class MessageDirection(str, Enum):
    """Message direction."""
    OUTBOUND = "outbound"
    INBOUND = "inbound"


class MessageChannel(str, Enum):
    """Communication channel."""
    EMAIL = "email"
    LINKEDIN = "linkedin"
    SMS = "sms"


class TaskType(str, Enum):
    INTERVIEW = "interview"
    APPLICATION = "application"
    EMAIL = "email"
    RESPOND = "respond"
    MISC = "misc"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class TaskPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
