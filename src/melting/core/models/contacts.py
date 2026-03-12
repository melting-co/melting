"""
Contact Domain Models

Models for contact-related operations including:
- Contact entity (database model)
- Contact tracking entity
- Contact activity
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Enums
# =============================================================================


class ContactTemperature(str, Enum):
    """Relationship warmth - how well do we know this person?"""
    COLD = "cold"
    WARM = "warm"
    HOT = "hot"


# =============================================================================
# Entity Models (Database)
# =============================================================================


class Contact(BaseModel):
    """
    Contact model - V2 schema.

    V2 changes:
    - Global entity (no user_id) - user relationship in contact_tracking
    - enrichment: JSONB for Apollo data
    """
    id: str
    company_id: str

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    # Core identity
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None

    # Role info
    title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None

    # Enrichment
    apollo_id: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', mode='before')
    @classmethod
    def parse_enrichment(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Source
    source: Optional[str] = None
    discovered_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    @property
    def full_name(self) -> str:
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name or self.last_name or ""

    class Config:
        from_attributes = True


class ContactTracking(BaseModel):
    """
    User's tracking relationship with a contact.

    V2 Redesign: Separates relationship state (temperature) from enrollment state.
    - temperature: How well do we know this person? (cold/warm/hot)
    - enrollment_status: Is this contact in an outreach sequence? (draft_pending/awaiting_response/paused/NULL)
    """
    user_id: str
    contact_id: str

    @field_validator('user_id', 'contact_id', 'sequence_id', 'draft_message_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    @field_validator('tags', 'gmail_thread_ids', mode='before')
    @classmethod
    def convert_list_fields(cls, v):
        """Convert NULL from database to empty list."""
        if v is None:
            return []
        return v

    # =========================================================================
    # RELATIONSHIP STATE (user-controlled, independent of enrollment)
    # =========================================================================

    # Relationship warmth
    temperature: str = "cold"  # 'cold', 'warm', 'hot'

    # User bookmark
    is_starred: bool = False

    # User's relationship data
    notes: Optional[str] = None
    tags: List[str] = []
    how_we_met: Optional[str] = None
    can_refer_me: bool = False

    # Communication history
    times_contacted: int = 0
    last_contacted_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None

    # =========================================================================
    # ENROLLMENT STATE (system-controlled, nullable = not enrolled)
    # =========================================================================

    # Active sequence (NULL = not enrolled)
    sequence_id: Optional[str] = None

    # Enrollment status (NULL when sequence_id is NULL)
    enrollment_status: Optional[str] = None  # 'draft_pending', 'awaiting_response', 'paused'

    # Sequence progress
    current_step: int = 0
    next_step_at: Optional[datetime] = None
    draft_message_id: Optional[str] = None
    gmail_thread_ids: List[str] = []  # All Gmail thread IDs with this contact

    # Error tracking
    error_message: Optional[str] = None
    error_count: int = 0

    # =========================================================================
    # TIMESTAMPS
    # =========================================================================
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @property
    def is_enrolled(self) -> bool:
        """Derived: True when actively in a sequence."""
        return self.sequence_id is not None


class ContactActivity(BaseModel):
    """Contact outreach timeline event."""
    id: str
    user_id: str
    contact_id: str
    message_id: Optional[str] = None

    @field_validator('id', 'user_id', 'contact_id', 'message_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    activity_type: str
    title: str
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    @field_validator('metadata', mode='before')
    @classmethod
    def parse_metadata(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    occurred_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Response Models
# =============================================================================


class ContactTrackingResponse(BaseModel):
    """Response model for contact tracking operations."""
    user_id: str
    contact_id: str
    # Relationship state
    temperature: str
    is_starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool
    # Communication history
    times_contacted: int
    last_contacted_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None
    # Enrollment state
    is_enrolled: bool
    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int
    next_step_at: Optional[datetime] = None
    draft_message_id: Optional[str] = None
    gmail_thread_ids: List[str]
    error_message: Optional[str] = None
    error_count: int
    # Timestamps
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_tracking(cls, tracking: ContactTracking) -> "ContactTrackingResponse":
        """Create response from ContactTracking entity."""
        return cls(
            user_id=tracking.user_id,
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
            error_message=tracking.error_message,
            error_count=tracking.error_count,
            created_at=tracking.created_at,
            updated_at=tracking.updated_at,
        )


class ContactActivityResponse(BaseModel):
    """Response model for contact activity."""
    id: str
    user_id: str
    contact_id: str
    message_id: Optional[str] = None
    activity_type: str
    title: str
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    occurred_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_activity(cls, activity: ContactActivity) -> "ContactActivityResponse":
        """Create response from ContactActivity entity."""
        return cls(
            id=activity.id,
            user_id=activity.user_id,
            contact_id=activity.contact_id,
            message_id=activity.message_id,
            activity_type=activity.activity_type,
            title=activity.title,
            notes=activity.notes,
            metadata=activity.metadata,
            occurred_at=activity.occurred_at,
            created_at=activity.created_at,
        )

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "ContactActivityResponse":
        """Create response from a database row dict (e.g., from joined query)."""
        return cls(
            id=convert_uuid(row["id"]),
            user_id=convert_uuid(row["user_id"]),
            contact_id=convert_uuid(row["contact_id"]),
            message_id=convert_uuid(row["message_id"]) if row.get("message_id") else None,
            activity_type=row["activity_type"],
            title=row["title"],
            notes=row.get("notes"),
            metadata=jsonb_to_dict(row["metadata"]) if row.get("metadata") else None,
            occurred_at=row.get("occurred_at"),
            created_at=row.get("created_at"),
        )


class TrackedContactsResponse(BaseModel):
    """Response for paginated tracked contacts list with counts."""
    contacts: List[Any]
    total_count: int
    temperature_counts: Dict[str, int]


class ContactTrackingInfo(BaseModel):
    """Nested tracking info for TrackedContactWithDetails."""
    id: str
    status: Optional[str] = None
    warmth: str
    sequence_id: Optional[str] = None
    sequence_step: int
    notes: Optional[str] = None
    is_enrolled: bool
    last_contact_at: Optional[str] = None
    last_response_at: Optional[str] = None


class ContactCompanyInfo(BaseModel):
    """Nested company info for TrackedContactWithDetails."""
    id: str
    name: str


class TrackedContactWithDetails(BaseModel):
    """Full tracked contact response with contact details and tracking info."""
    id: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    linkedin_url: Optional[str] = None
    company: ContactCompanyInfo
    tracking: ContactTrackingInfo
    created_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedContactWithDetails":
        """Create from joined query row dict."""
        # Helper to format datetime
        def format_datetime(val: Any) -> Optional[str]:
            if val is None:
                return None
            if isinstance(val, str):
                return val
            return val.isoformat()

        return cls(
            id=str(row["contact_id"]),
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            title=row["title"],
            linkedin_url=row["linkedin_url"],
            company=ContactCompanyInfo(
                id=str(row["company_id"]),
                name=row["company_name"],
            ),
            tracking=ContactTrackingInfo(
                id=str(row["contact_id"]),
                status=row["enrollment_status"] or "identified",
                warmth=row["temperature"],
                sequence_id=str(row["sequence_id"]) if row["sequence_id"] else None,
                sequence_step=row["current_step"],
                notes=row["notes"],
                is_enrolled=row["sequence_id"] is not None,
                last_contact_at=format_datetime(row.get("last_contacted_at")),
                last_response_at=format_datetime(row.get("last_response_at")),
            ),
            created_at=format_datetime(row.get("created_at")),
        )


class TrackedContactListItem(BaseModel):
    """
    Contact list item with tracking info joined.

    Returned by: get_tracked_contacts (list)
    """
    # Tracking fields
    user_id: str
    contact_id: str
    temperature: str = "cold"
    is_starred: bool = False
    notes: Optional[str] = None
    tags: List[str] = []
    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int = 0

    # Contact fields
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    linkedin_url: Optional[str] = None

    # Company fields
    company_id: str
    company_name: Optional[str] = None

    @field_validator('user_id', 'contact_id', 'company_id', 'sequence_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    @field_validator('tags', mode='before')
    @classmethod
    def convert_tags(cls, v):
        if v is None:
            return []
        return v

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedContactListItem":
        """Create from a joined query row dict."""
        return cls(**row)

    class Config:
        from_attributes = True
