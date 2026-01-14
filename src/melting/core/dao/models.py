"""
Pydantic models for Melting
These models provide type safety and automatic type conversion (e.g., UUID → str)
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict

# =============================================================================
# Job Lifecycle Enums
# =============================================================================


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
# Sequence Enums
# =============================================================================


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


class SequenceStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class EnrollmentStatus(str, Enum):
    ACTIVE = "active"  # Ready for draft generation
    DRAFT_PENDING = "draft_pending"  # Draft ready for review
    AWAITING_RESPONSE = "awaiting_response"  # Sent, waiting for reply
    PAUSED = "paused"  # User paused
    ENGAGED = "engaged"  # Contact replied
    EXHAUSTED = "exhausted"  # No response, sequence completed
    BOUNCED = "bounced"  # Email bounced
    ERROR = "error"  # Generation error


class User(BaseModel):
    """
    User model - matches users table schema

    Note: id field is str (not UUID) - Pydantic auto-converts UUID → string
    """
    id: str  # Auto-converts UUID from database to string

    @field_validator('id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        if isinstance(v, UUID):
            return str(v)
        return v

    username: str
    email: str
    password_hash: str = Field(exclude=True)  # Hidden from API responses
    is_active: bool
    is_admin: bool = False
    must_change_password: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None

    # User info (top-level columns)
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_username: Optional[str] = None
    phone_number: Optional[str] = None

    # Password reset fields
    password_reset_token_expires_at: Optional[datetime] = None

    # Resume fields
    resume_text: Optional[str] = None
    resume_file_url: Optional[str] = None
    resume_file_name: Optional[str] = None
    resume_uploaded_at: Optional[datetime] = None

    # Job enrichment stats
    jobs_enriched: int = 0

    # User preferences (job search and email preferences)
    preferences: Optional[Dict[str, Any]] = None
    # Structure: { "job": { "titles": [], "locations": [], "salaryMin": ... },
    #              "email": { "tone": "...", "signature": "..." } }

    @field_validator('preferences', mode='before')
    @classmethod
    def parse_preferences_jsonb(cls, v):
        """Convert JSON string from DB to dict if needed"""
        return jsonb_to_dict(v)

    # AI-generated profile for matching (from resume + preferences)
    ai_profile: Optional[Dict[str, Any]] = None
    # Structure: UserProfile model (summary, function, seniority, skills, goals, passions, values, ...)

    @field_validator('ai_profile', mode='before')
    @classmethod
    def parse_ai_profile_jsonb(cls, v):
        """Convert JSON string from DB to dict if needed"""
        return jsonb_to_dict(v)

    # Timestamps
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

    # Computed property for full name
    @property
    def full_name(self) -> Optional[str]:
        """Get full name from first_name and last_name."""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name or self.last_name

    class Config:
        from_attributes = True  # Allows User(**dict(row))


class Company(BaseModel):
    """
    Company model - matches companies table schema
    """
    id: str  # Auto-converts UUID from database to string

    @field_validator('id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    domain: Optional[str] = None

    # Job board URL (simplified from JSONB to string)
    job_board_url: Optional[str] = None  # e.g. "https://jobs.ashbyhq.com/eliseai"

    @field_validator('technologies', 'research_report', mode='before')
    @classmethod
    def parse_jsonb_fields(cls, v):
        """Convert JSON string from DB to dict/list if needed"""
        return jsonb_to_dict(v)

    # Career page scraping fields
    job_scrape_status: Optional[str] = None  # 'queued', 'processing', 'complete', 'complete_no_jobs', 'failed'
    job_scrape_attempts: int = 0
    last_job_scrape_at: Optional[datetime] = None
    scrape_job_id: Optional[str] = None  # ID of queued scrape job (if any)
    scrape_started_at: Optional[datetime] = None  # When current scrape started (for lock timeout)
    job_scrape_error: Optional[str] = None  # Error message from last failed scrape

    # Contacts search fields (mirrors jobs pattern)
    contacts_search_status: Optional[str] = None  # 'queued', 'complete', 'failed'
    last_contacts_search_at: Optional[datetime] = None
    contacts_search_started_at: Optional[datetime] = None  # lock
    contacts_search_error: Optional[str] = None

    # Apollo.io enrichment fields
    apollo_organization_id: Optional[str] = None
    revenue: Optional[int] = None  # Annual revenue in USD
    funding_stage: Optional[str] = None  # Series A, B, C, etc.
    funding_total: Optional[int] = None  # Total funding raised in USD
    phone: Optional[str] = None
    technologies: List[str] = []  # Tech stack (JSONB array)
    enriched_at: Optional[datetime] = None

    # Company research report (Claude web search)
    research_report: Optional[Dict[str, Any]] = None  # Structured report sections
    research_report_generated_at: Optional[datetime] = None
    research_status: Optional[str] = None  # 'generating', 'completed', 'failed'

    # News/blog discovery
    news_status: Optional[str] = None  # 'processing', 'completed', 'failed'
    news_last_updated_at: Optional[datetime] = None
    news_error: Optional[str] = None
    blog_url: Optional[str] = None
    news_requested_by_user_id: Optional[str] = None  # User who initiated discovery (for LLM billing)

    @field_validator('news_requested_by_user_id', mode='before')
    @classmethod
    def convert_news_user_uuid(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    # =========================================================================
    # BUSINESS METHODS
    # =========================================================================

    def is_scrape_in_progress(self, timeout_seconds: int = 60) -> bool:
        """Check if a job scrape is currently in progress for this company."""
        if not self.scrape_started_at:
            return False
        elapsed = (datetime.now(timezone.utc).replace(tzinfo=None) - self.scrape_started_at).total_seconds()
        return elapsed < timeout_seconds

    def is_contacts_search_in_progress(self, timeout_seconds: int = 60) -> bool:
        """Check if a contacts search is currently in progress for this company."""
        if not self.contacts_search_started_at:
            return False
        elapsed = (datetime.now(timezone.utc).replace(tzinfo=None) - self.contacts_search_started_at).total_seconds()
        return elapsed < timeout_seconds

    def is_enrichment_stale(self, days: int = 30) -> bool:
        """Check if company enrichment data is stale (older than N days)."""
        if not self.enriched_at:
            return True
        age = (datetime.now(timezone.utc).replace(tzinfo=None) - self.enriched_at).days
        return age > days

    def is_research_stale(self, days: int = 7) -> bool:
        """Check if research report is stale (older than N days)."""
        if not self.research_report_generated_at:
            return True
        gen_at = self.research_report_generated_at
        if gen_at.tzinfo is None:
            gen_at = gen_at.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - gen_at
        return age.days > days


class Job(BaseModel):
    """
    Job model - matches jobs table schema
    """
    id: str  # Auto-converts UUID from database to string
    company_id: str  # Auto-converts UUID from database to string

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    title: str
    location: Optional[str] = None
    role_type: Optional[str] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None
    raw_html_temp: Optional[str] = None
    markdown_temp: Optional[str] = None
    raw_html_s3_key: Optional[str] = None
    markdown_s3_key: Optional[str] = None
    application_url: str
    posted_date: Optional[datetime] = None
    scraper_source: Optional[str] = None
    external_id: Optional[str] = None
    scraper_metadata: Dict[str, Any] = {}
    raw_data: Optional[Dict[str, Any]] = None

    @field_validator('scraper_metadata', 'raw_data', 'job_details', mode='before')
    @classmethod
    def parse_jsonb_fields(cls, v):
        """Convert JSON string from DB to dict if needed"""
        return jsonb_to_dict(v)

    scraped_at: Optional[datetime] = None
    is_active: bool = True
    deactivated_at: Optional[datetime] = None

    # Job enrichment fields
    job_details: Optional[Dict[str, Any]] = None
    job_details_scraped_at: Optional[datetime] = None
    enrichment_status: Optional[str] = None  # null | 'in_progress' | 'completed' | 'failed'
    enrichment_started_at: Optional[datetime] = None
    enrichment_requested_by: Optional[str] = None  # User who triggered enrichment
    enrichment_error: Optional[str] = None

    @field_validator('enrichment_requested_by', mode='before')
    @classmethod
    def convert_enrichment_user_uuid(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    # =========================================================================
    # BUSINESS METHODS
    # =========================================================================

    def is_fresh(self, days: int = 7) -> bool:
        """Check if job listing is fresh (scraped within N days)."""
        if not self.scraped_at:
            return False
        age = (datetime.now(timezone.utc).replace(tzinfo=None) - self.scraped_at).days
        return age <= days

    def is_enrichment_in_progress(self, timeout_seconds: int = 300) -> bool:
        """Check if job enrichment is currently in progress."""
        if self.enrichment_status != "in_progress":
            return False
        if not self.enrichment_started_at:
            return False
        elapsed = (datetime.now(timezone.utc).replace(tzinfo=None) - self.enrichment_started_at).total_seconds()
        return elapsed < timeout_seconds

    def is_enriched(self) -> bool:
        """Check if job has been enriched with detailed information."""
        return self.enrichment_status == "completed" and self.job_details is not None

    def has_salary_info(self) -> bool:
        """Check if job has salary information."""
        return self.salary_min is not None or self.salary_max is not None


class Message(BaseModel):
    """
    Message model - matches email_messages table schema
    """
    id: str

    @field_validator('id', 'user_id', 'contact_id', 'company_id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if v is None:
            return v
        if isinstance(v, UUID):
            return str(v)
        return v

    @field_validator('attachments', mode='before')
    @classmethod
    def parse_attachments_jsonb(cls, v):
        """Convert JSON string from DB to dict if needed"""
        return jsonb_to_dict(v)

    user_id: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None

    # Email content
    from_email: str
    to_email: str
    to_name: Optional[str] = None
    subject: str
    body_text: str

    # Gmail tracking
    gmail_message_id: Optional[str] = None
    gmail_thread_id: Optional[str] = None

    # Status and type
    direction: str  # 'sent' or 'received'
    status: Optional[str] = "sent"  # 'draft', 'sent', 'failed'
    message_type: Optional[str] = None  # 'cold_outreach', 'followup', 'thank_you'
    handled: bool = False  # For received messages: TRUE when user has replied

    # Template tracking
    template_id: Optional[str] = None

    # Attachments (resume files, links)
    # Structure: {"resume": {...}, "links": [...]}
    attachments: Optional[Dict[str, Any]] = None

    # Timestamps
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    # =========================================================================
    # BUSINESS METHODS
    # =========================================================================

    def is_draft(self) -> bool:
        """Check if message is a draft."""
        return self.status == "draft"

    def is_sent(self) -> bool:
        """Check if message has been sent."""
        return self.status == "sent"

    def is_received(self) -> bool:
        """Check if message was received (not sent by user)."""
        return self.direction == "received"

    def is_outbound(self) -> bool:
        """Check if message was sent by user."""
        return self.direction == "sent"

    def needs_reply(self) -> bool:
        """Check if received message needs a reply (not yet handled)."""
        return self.is_received() and not self.handled


class Template(BaseModel):
    """
    Template model - matches email_templates table schema
    """
    id: str  # 'cold_outreach' for system, UUID string for user templates

    @field_validator('user_id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if v is None:
            return v
        if isinstance(v, UUID):
            return str(v)
        return v

    user_id: Optional[str] = None  # NULL = system template, set = user template
    name: str
    description: Optional[str] = None
    subject_template: str
    body_template: str
    category: Optional[str] = None  # 'outreach', 'followup', 'thank_you', 'general'
    is_active: bool = True

    # Computed fields (set by DAO, not from DB)
    is_system: bool = False  # True if user_id is None
    is_favorite: bool = False  # From user_template_preferences join

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    # =========================================================================
    # BUSINESS METHODS
    # =========================================================================

    def is_user_template(self) -> bool:
        """Check if this is a user-created template (not system)."""
        return self.user_id is not None

    def get_variables(self) -> Set[str]:
        """
        Extract placeholder variables from subject and body templates.
        Returns set of variable names like {'contact_name', 'company_name'}.
        """
        import re
        pattern = r'\{(\w+)\}'
        subject_vars = set(re.findall(pattern, self.subject_template))
        body_vars = set(re.findall(pattern, self.body_template))
        return subject_vars | body_vars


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
# Sequence Models
# =============================================================================


class SequenceStep(BaseModel):
    """A single step in a sequence."""

    step_number: int
    delay_days: int
    email_type: str  # "initial", "followup_1", "final"
    template_id: Optional[str] = None  # References email_templates.id for user templates
    subject_template: Optional[str] = None  # Inline fallback
    body_template: Optional[str] = None  # Inline fallback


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
    final_response_window_days: int = 7  # Days to wait after last step before marking exhausted
    created_at: datetime
    updated_at: datetime


class SequenceEnrollment(BaseModel):
    """A contact enrolled in a sequence."""

    id: str
    sequence_id: str
    contact_id: str
    current_step: int
    status: EnrollmentStatus
    draft_message_id: Optional[str] = None  # FK to email_messages table
    original_subject: Optional[str] = None
    context_used: Optional[Dict[str, Any]] = None
    hooks_used: Optional[List[str]] = None
    enrolled_at: datetime
    next_step_at: Optional[datetime] = None
    last_sent_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    error_count: int = 0


class ContactRelationship(BaseModel):
    """User-specific contact relationship metadata.

    This is separate from sequence_enrollments which tracks outreach workflow state.
    Relationship data persists across all sequences for a contact.
    """

    id: str
    user_id: str
    contact_id: str
    notes: Optional[str] = None
    tags: List[str] = []
    how_we_met: Optional[str] = None
    can_refer_me: bool = False
    is_starred: bool = False
    is_engaged: bool = False
    engaged_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
