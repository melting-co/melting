"""
Database Entity Models

All models that map directly to database tables, plus composite models
for joined data returned by managers.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from melting.core.models.enums import TaskPriority, TaskStatus, TaskType
from melting.core.models.schemas import (
    ContactCompanyInfo,
    ContactTrackingInfo,
    InterestLevel,
    JobActivityResponse,
    JobCompanyInfo,
    JobTrackingDetails,
    PendingDraftContact,
    PendingDraftSequence,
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
    "FullTrackedJob",
    "TrackedContactWithDetails",
    "TrackedContactListItem",
    "TrackedCompanyWithDetails",
    "TrackedCompanyWithStats",
    "PendingDraft",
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

    resume: Optional[Dict[str, Any]] = None
    profile: Optional[Dict[str, Any]] = None
    gmail: Optional[Dict[str, Any]] = Field(default=None, exclude=True)

    @field_validator('resume', 'profile', 'gmail', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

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
        return self.resume.get("text") if self.resume else None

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
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', 'research_report', 'signals', 'culture_review', 'culture_scraped_content', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    research_status: Optional[str] = None
    research_report: Optional[Dict[str, Any]] = None
    research_generated_at: Optional[datetime] = None

    news_status: Optional[str] = None
    news_error: Optional[str] = None
    blog_url: Optional[str] = None
    news_updated_at: Optional[datetime] = None

    signals: Optional[Dict[str, Any]] = None
    signals_updated_at: Optional[datetime] = None

    culture_review_status: Optional[str] = None
    culture_review: Optional[Dict[str, Any]] = None
    culture_review_generated_at: Optional[datetime] = None
    culture_review_error: Optional[str] = None
    culture_scraped_content: Optional[Dict[str, Any]] = None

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
    interview_date: Optional[datetime] = None
    notes: Optional[str] = None
    offer: Optional[Dict[str, Any]] = None

    @field_validator('offer', mode='before')
    @classmethod
    def parse_offer(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    form_url: Optional[str] = None
    application_state: Optional[str] = None
    application_submitted_at: Optional[datetime] = None
    application_draft: Optional[Dict[str, Any]] = None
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
    enrichment: Optional[Dict[str, Any]] = None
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
    """Maps to: applications table (user onboarding applications)"""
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


class FullTrackedJob(BaseModel):
    """Full tracked job response with job details, tracking, company, and activities."""
    id: str
    company_id: str
    title: str
    location: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    application_url: str
    source: Optional[str] = None
    external_id: Optional[str] = None
    is_active: bool
    posted_at: Optional[str] = None
    discovered_at: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enrichment_status: Optional[str] = None
    enriched_at: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    tracking: JobTrackingDetails
    company: Optional[JobCompanyInfo] = None
    activities: list[JobActivityResponse]
    interviews: list = []

    @classmethod
    def from_job_and_tracking(
        cls,
        job: Job,
        tracking: JobTracking,
        company: Optional[Any],
        activities: list[JobActivity],
    ) -> "FullTrackedJob":
        return cls(
            id=job.id,
            company_id=job.company_id,
            title=job.title,
            location=job.location,
            department=job.department,
            seniority=job.seniority,
            employment_type=job.employment_type,
            remote_policy=job.remote_policy,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            application_url=job.application_url,
            source=job.source,
            external_id=job.external_id,
            is_active=job.is_active,
            posted_at=job.posted_at.isoformat() if job.posted_at else None,
            discovered_at=job.discovered_at.isoformat() if job.discovered_at else None,
            enrichment=job.enrichment,
            enrichment_status=job.enrichment_status,
            enriched_at=job.enriched_at.isoformat() if job.enriched_at else None,
            created_at=job.created_at.isoformat() if job.created_at else None,
            updated_at=job.updated_at.isoformat() if job.updated_at else None,
            tracking=JobTrackingDetails(
                status=tracking.status,
                applied_at=tracking.applied_at.isoformat() if tracking.applied_at else None,
                interview_date=tracking.interview_date.isoformat() if tracking.interview_date else None,
                notes=tracking.notes,
                offer_details=tracking.offer,
                form_url=tracking.form_url,
                application_state=tracking.application_state,
                application_submitted_at=tracking.application_submitted_at.isoformat() if tracking.application_submitted_at else None,
                application_draft=tracking.application_draft,
                application_error=tracking.application_error,
                created_at=tracking.created_at.isoformat() if tracking.created_at else None,
                updated_at=tracking.updated_at.isoformat() if tracking.updated_at else None,
            ),
            company=JobCompanyInfo(
                id=company.id,
                name=company.name,
                domain=company.domain,
                logo_url=company.logo_url,
            ) if company else None,
            activities=[JobActivityResponse.from_activity(a) for a in activities],
            interviews=[],
        )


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
                linkedin_outreach_status=row.get("linkedin_outreach_status"),
                linkedin_connect_sent_at=format_datetime(row.get("linkedin_connect_sent_at")),
            ),
            created_at=format_datetime(row.get("created_at")),
        )


class TrackedContactListItem(BaseModel):
    """Contact list item with tracking info joined."""
    user_id: str
    contact_id: str
    temperature: str = "cold"
    is_starred: bool = False
    notes: Optional[str] = None
    tags: List[str] = []
    sequence_id: Optional[str] = None
    enrollment_status: Optional[str] = None
    current_step: int = 0

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    linkedin_url: Optional[str] = None

    company_id: str
    company_name: Optional[str] = None

    linkedin_outreach_status: Optional[str] = None
    linkedin_connect_sent_at: Optional[datetime] = None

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
        return cls(**row)

    class Config:
        from_attributes = True


class TrackedCompanyWithDetails(BaseModel):
    """Tracked company with full company details joined."""
    user_id: str
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    tracked_at: datetime
    updated_at: datetime

    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None

    @field_validator("user_id", "company_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedCompanyWithDetails":
        return cls(**row)

    class Config:
        from_attributes = True


class TrackedCompanyWithStats(BaseModel):
    """Tracked company with full details and activity stats."""
    user_id: str
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    tracked_at: datetime
    updated_at: datetime

    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None

    jobs_count: int = 0
    jobs_active: int = 0
    contacts_count: int = 0
    contacts_enrolled: int = 0
    drafts_pending: int = 0
    activity_score: int = 1

    @field_validator("user_id", "company_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedCompanyWithStats":
        return cls(**row)

    class Config:
        from_attributes = True


class PendingDraft(BaseModel):
    """Pending draft awaiting approval."""
    id: str
    contact_id: str
    contact: PendingDraftContact
    sequence: PendingDraftSequence
    subject: Optional[str] = None
    body: str
    created_at: datetime

    @field_validator('id', 'contact_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "PendingDraft":
        contact_data = row["contact"]
        sequence_data = row["sequence"]
        return cls(
            id=row["id"],
            contact_id=row["contact_id"],
            contact=PendingDraftContact(
                first_name=contact_data["first_name"],
                last_name=contact_data["last_name"],
                email=contact_data["email"],
                title=contact_data["title"],
                company_name=contact_data["company_name"],
            ),
            sequence=PendingDraftSequence(
                name=sequence_data["name"],
                step=sequence_data["step"],
                total_steps=sequence_data["total_steps"],
            ),
            subject=row["subject"],
            body=row["body"],
            created_at=row["created_at"],
        )
