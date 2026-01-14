"""
Pydantic models for Melting V2

V2 Schema Changes:
- User: dropped username, resume/profile/gmail as JSONB
- Company: enrichment JSONB, signals JSONB
- Job: enrichment JSONB (consolidated)
- Contact: global (no user_id), enrichment JSONB
- New tracking tables: company_tracking, job_tracking, contact_tracking
- contact_tracking includes sequence enrollment state (no separate sequence_enrollments table)
- Renamed: email_messages -> outreach_messages, email_templates -> outreach_templates
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from melting_v2.core.utils.jsonb_utils import jsonb_to_dict

# =============================================================================
# Enums
# =============================================================================


class ContactTemperature(str, Enum):
    """Relationship warmth - how well do we know this person?"""
    COLD = "cold"
    WARM = "warm"
    HOT = "hot"


class EnrollmentStatus(str, Enum):
    """Sequence enrollment status - is the contact in an active outreach sequence?"""
    DRAFT_PENDING = "draft_pending"      # Draft awaiting user approval
    AWAITING_RESPONSE = "awaiting_response"  # Sent, waiting for response or next step
    PAUSED = "paused"                    # User paused this enrollment


class JobTrackingStatus(str, Enum):
    """Job application pipeline status."""
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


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


# =============================================================================
# UUID Validator Mixin
# =============================================================================


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# User Model (V2)
# =============================================================================


class User(BaseModel):
    """
    User model - V2 schema.

    V2 changes:
    - No username field (email is the identifier)
    - resume: JSONB with text, gcs_key, gcs_bucket, file_name, size_bytes, uploaded_at
    - profile: JSONB merged preferences + ai_profile
    - gmail: JSONB with OAuth credentials
    """
    id: str

    @field_validator('id', mode='before')
    @classmethod
    def convert_id_uuid(cls, v):
        return convert_uuid(v)

    email: str
    password_hash: str = Field(exclude=True)
    is_active: bool = True
    is_admin: bool = False
    must_change_password: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None

    # User info
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_username: Optional[str] = None
    phone_number: Optional[str] = None

    # V2: JSONB fields
    resume: Optional[Dict[str, Any]] = None
    profile: Optional[Dict[str, Any]] = None
    gmail: Optional[Dict[str, Any]] = None

    @field_validator('resume', 'profile', 'gmail', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Invite flow
    temp_password_expires_at: Optional[datetime] = None

    # Password reset
    password_reset_token_hash: Optional[str] = None
    password_reset_token_expires_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

    @property
    def full_name(self) -> Optional[str]:
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name or self.last_name

    @property
    def gmail_email(self) -> Optional[str]:
        """Get Gmail email from gmail JSONB."""
        return self.gmail.get("email") if self.gmail else None

    @property
    def resume_text(self) -> Optional[str]:
        """Get resume text from resume JSONB."""
        return self.resume.get("text") if self.resume else None

    class Config:
        from_attributes = True


# =============================================================================
# Company Model (V2)
# =============================================================================


class Company(BaseModel):
    """
    Company model - V2 schema.

    V2 changes:
    - enrichment: JSONB for Apollo data (revenue, funding_stage, etc.)
    - signals: JSONB for real-time intelligence (funding, hiring, news)
    - Simplified status fields
    """
    id: str

    @field_validator('id', mode='before')
    @classmethod
    def convert_id_uuid(cls, v):
        return convert_uuid(v)

    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_url: Optional[str] = None

    # Basic info
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None

    # Job board detection
    job_board_url: Optional[str] = None

    # Jobs discovery status
    jobs_scrape_status: Optional[str] = None
    jobs_scrape_error: Optional[str] = None
    last_jobs_scrape_at: Optional[datetime] = None

    # Contact discovery status
    contact_search_status: Optional[str] = None
    contact_search_error: Optional[str] = None
    last_contact_search_at: Optional[datetime] = None

    # Apollo enrichment (V2: JSONB)
    apollo_id: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', 'research_report', 'signals', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Research report
    research_status: Optional[str] = None
    research_report: Optional[Dict[str, Any]] = None
    research_generated_at: Optional[datetime] = None

    # News discovery
    news_status: Optional[str] = None
    news_error: Optional[str] = None
    blog_url: Optional[str] = None
    news_updated_at: Optional[datetime] = None

    # Signals (V2: JSONB for funding, hiring, news events)
    signals: Optional[Dict[str, Any]] = None
    signals_updated_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Job Model (V2)
# =============================================================================


class Job(BaseModel):
    """
    Job model - V2 schema.

    V2 changes:
    - enrichment: JSONB for detailed job data (description, requirements, benefits, tech_stack)
    - Simplified field names (seniority not seniority_level)
    """
    id: str
    company_id: str

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    title: str
    location: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None

    # Salary
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = "USD"

    # Application
    application_url: str

    # Enrichment (V2: JSONB)
    enrichment: Optional[Dict[str, Any]] = None
    enrichment_status: Optional[str] = None
    enrichment_error: Optional[str] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', mode='before')
    @classmethod
    def parse_enrichment(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Source
    source: Optional[str] = None
    external_id: Optional[str] = None

    # Lifecycle
    is_active: bool = True
    deactivated_at: Optional[datetime] = None

    # Dates
    posted_at: Optional[datetime] = None
    discovered_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Contact Model (V2 - Global)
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


# =============================================================================
# Tracking Models (V2 - User Relationships)
# =============================================================================


class CompanyTracking(BaseModel):
    """User's tracking relationship with a company."""
    user_id: str
    company_id: str

    @field_validator('user_id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    interest_level: str = "interested"
    notes: Optional[str] = None

    tracked_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobTracking(BaseModel):
    """User's tracking relationship with a job."""
    user_id: str
    job_id: str

    @field_validator('user_id', 'job_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    status: str = "saved"
    applied_at: Optional[datetime] = None
    interview_date: Optional[datetime] = None
    notes: Optional[str] = None
    offer: Optional[Dict[str, Any]] = None

    @field_validator('offer', mode='before')
    @classmethod
    def parse_offer(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    created_at: datetime
    updated_at: datetime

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


# =============================================================================
# Sequence Model (V2)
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
# Outreach Models (V2 - renamed from email_*)
# =============================================================================


class OutreachMessage(BaseModel):
    """
    Outreach message - renamed from email_messages.

    V2: Multi-channel support (email, LinkedIn, SMS), both directions.
    Added: attachments JSONB, updated_at timestamp.
    """
    id: str
    user_id: str
    contact_id: str
    sequence_id: Optional[str] = None
    template_id: Optional[str] = None

    @field_validator('id', 'user_id', 'contact_id', 'sequence_id', 'template_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    channel: str = "email"
    direction: str = "outbound"

    subject: Optional[str] = None
    body: str
    attachments: Optional[List[Dict[str, Any]]] = None  # [{filename, gcs_key, size_bytes, mime_type}]

    @field_validator('attachments', mode='before')
    @classmethod
    def parse_attachments(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Email-specific
    gmail_message_id: Optional[str] = None
    gmail_thread_id: Optional[str] = None

    # Sequence context
    sequence_step: Optional[int] = None

    # Status
    status: str = "draft"

    # Timestamps
    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None

    # Error tracking
    error_message: Optional[str] = None
    bounce_type: Optional[str] = None

    class Config:
        from_attributes = True


class OutreachTemplate(BaseModel):
    """
    Outreach template - renamed from email_templates.

    V2: Multi-channel support.
    """
    id: str
    user_id: str

    @field_validator('id', 'user_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    name: str
    channel: str = "email"
    category: Optional[str] = None

    subject: Optional[str] = None
    body: str

    variables: List[str] = []

    @field_validator('variables', mode='before')
    @classmethod
    def parse_variables(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v

    # Attachment settings
    attach_resume: bool = False

    times_used: int = 0
    last_used_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Activity Models (V2)
# =============================================================================


class JobActivity(BaseModel):
    """Job application timeline event."""
    id: str
    user_id: str
    job_id: str
    contact_id: Optional[str] = None

    @field_validator('id', 'user_id', 'job_id', 'contact_id', mode='before')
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
# Admin Models (V2)
# =============================================================================


class Application(BaseModel):
    """User onboarding application."""
    id: str

    @field_validator('id', 'reviewed_by', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    email: str
    name: str
    linkedin_url: Optional[str] = None

    job_search_stage: str
    urgency: str
    current_status: str

    referral_source: Optional[str] = None
    additional_info: Optional[str] = None

    status: str = "pending"
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    admin_notes: Optional[str] = None

    ip_address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
