"""
Database Entity Models

All models that map directly to database tables.
Composite joined-query models live in schemas.py.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from melting.core.models.enums import TaskPriority, TaskStatus, TaskType
from melting.core.models.schemas import (
    ApplicationDraft,
    CompanyEnrichment,
    CompanyResearchReport,
    CompanySignals,
    ContactEnrichment,
    JobEnrichment,
    OfferDetails,
    ResumeData,
    SequenceStepData,
    UserProfileData,
)
from melting.core.models.utils import convert_uuid, jsonb_to_dict

__all__ = [
    "User",
    "Company",
    "CompanyTracking",
    "Job",
    "JobTracking",
    "JobActivity",
    "Contact",
    "ContactTracking",
    "ContactActivity",
    "Sequence",
    "OutreachMessage",
    "OutreachTemplate",
    "Interview",
    "Task",
    "NewsArticle",
    "Application",
]


class User(BaseModel):
    """Maps to: users table"""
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

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_username: Optional[str] = None
    phone_number: Optional[str] = None

    resume: Optional[ResumeData] = None
    profile: Optional[UserProfileData] = None
    gmail: Optional[Dict[str, Any]] = Field(default=None, exclude=True)

    @field_validator('resume', 'profile', 'gmail', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    credit_balance_cents: int = 500

    temp_password_expires_at: Optional[datetime] = None
    password_reset_token_hash: Optional[str] = Field(default=None, exclude=True)
    password_reset_token_expires_at: Optional[datetime] = None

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
        return self.gmail.get("email") if self.gmail else None

    @property
    def resume_text(self) -> Optional[str]:
        return self.resume.text if self.resume else None

    class Config:
        from_attributes = True


class Company(BaseModel):
    """Maps to: companies table"""
    id: str

    @field_validator('id', mode='before')
    @classmethod
    def convert_id_uuid(cls, v):
        return convert_uuid(v)

    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    alternative_sources: Optional[List[str]] = None
    logo_url: Optional[str] = None

    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None

    jobs_scrape_status: Optional[str] = None
    jobs_scrape_error: Optional[str] = None
    last_jobs_scrape_at: Optional[datetime] = None
    jobs_discovery_count: int = 0
    jobs_discovery_reset_at: Optional[datetime] = None

    contact_search_status: Optional[str] = None
    contact_search_error: Optional[str] = None
    last_contact_search_at: Optional[datetime] = None

    apollo_id: Optional[str] = None
    enrichment: Optional[CompanyEnrichment] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', 'research_report', 'signals_snapshot', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    research_status: Optional[str] = None
    research_report: Optional[CompanyResearchReport] = None
    research_generated_at: Optional[datetime] = None

    news_status: Optional[str] = None
    news_error: Optional[str] = None
    blog_url: Optional[str] = None
    news_updated_at: Optional[datetime] = None

    signals_snapshot: Optional[CompanySignals] = None
    signals_updated_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CompanyTracking(BaseModel):
    """Maps to: company_tracking table"""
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


class Job(BaseModel):
    """Maps to: jobs table"""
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

    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = "USD"

    application_url: str

    enrichment: Optional[JobEnrichment] = None
    enrichment_status: Optional[str] = None
    enrichment_error: Optional[str] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', mode='before')
    @classmethod
    def parse_enrichment(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    source: Optional[str] = None
    external_id: Optional[str] = None

    is_active: bool = True
    deactivated_at: Optional[datetime] = None
    listing_removed_at: Optional[datetime] = None

    posted_at: Optional[datetime] = None
    discovered_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobTracking(BaseModel):
    """Maps to: job_tracking table"""
    user_id: str
    job_id: str

    @field_validator('user_id', 'job_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    status: str = "saved"
    applied_at: Optional[datetime] = None
    notes: Optional[str] = None
    offer: Optional[OfferDetails] = None

    @field_validator('offer', mode='before')
    @classmethod
    def parse_offer(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    form_url: Optional[str] = None
    application_state: Optional[str] = None
    application_submitted_at: Optional[datetime] = None
    application_draft: Optional[ApplicationDraft] = None
    application_error: Optional[str] = None

    @field_validator('application_draft', mode='before')
    @classmethod
    def parse_application_draft(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobActivity(BaseModel):
    """Maps to: job_activities table"""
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


class Contact(BaseModel):
    """Maps to: contacts table"""
    id: str
    company_id: str

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None

    title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None

    apollo_id: Optional[str] = None
    enrichment: Optional[ContactEnrichment] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', mode='before')
    @classmethod
    def parse_enrichment(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    source: Optional[str] = None
    discovered_at: Optional[datetime] = None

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
    """Maps to: contact_tracking table"""
    user_id: str
    contact_id: str

    @field_validator('user_id', 'contact_id', 'sequence_id', 'draft_message_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    @field_validator('tags', mode='before')
    @classmethod
    def convert_list_fields(cls, v):
        if v is None:
            return []
        return v

    temperature: str = "cold"
    is_starred: bool = False
    notes: Optional[str] = None
    tags: List[str] = []
    how_we_met: Optional[str] = None
    can_refer_me: bool = False

    times_contacted: int = 0
    last_contacted_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None

    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int = 0
    next_step_at: Optional[datetime] = None
    draft_message_id: Optional[str] = None

    linkedin_outreach_status: Optional[str] = None
    linkedin_connect_sent_at: Optional[datetime] = None

    error_message: Optional[str] = None
    error_count: int = 0

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @property
    def is_enrolled(self) -> bool:
        return self.sequence_id is not None


class ContactActivity(BaseModel):
    """Maps to: contact_activities table"""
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


class Sequence(BaseModel):
    """Maps to: sequences table"""
    id: str
    user_id: str
    company_id: str

    @field_validator('id', 'user_id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    name: str = "Outreach Sequence"
    status: str = "draft"
    steps: List[SequenceStepData] = []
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


class OutreachMessage(BaseModel):
    """Maps to: outreach_messages table"""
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
    attachments: Optional[List[Dict[str, Any]]] = None

    @field_validator('attachments', mode='before')
    @classmethod
    def parse_attachments(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    external_message_id: Optional[str] = None
    external_thread_id: Optional[str] = None

    sequence_step: Optional[int] = None
    status: str = "draft"

    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None

    error_message: Optional[str] = None
    bounce_type: Optional[str] = None

    class Config:
        from_attributes = True


class OutreachTemplate(BaseModel):
    """Maps to: outreach_templates table"""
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

    attach_resume: bool = False

    times_used: int = 0
    last_used_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class Interview(BaseModel):
    """Maps to: interviews table"""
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


class Task(BaseModel):
    """Maps to: tasks table"""
    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    type: TaskType
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    source_id: Optional[str] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('id', 'user_id', 'company_id', 'job_id', 'contact_id', 'source_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    class Config:
        from_attributes = True
        use_enum_values = True


class NewsArticle(BaseModel):
    """Maps to: company_news table"""
    id: str
    company_id: str
    article_url: str
    headline: Optional[str] = None
    tldr: Optional[str] = None
    published_date: Optional[datetime] = None
    discovered_at: Optional[datetime] = None
    generated_at: Optional[datetime] = None


class Application(BaseModel):
    """Maps to: signup_applications table (user onboarding applications)"""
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


