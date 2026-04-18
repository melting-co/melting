"""
Schema Models

JSONB field structures, external API models, nested helpers, and response models
that are not DB entities or joined composites.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from melting.core.models.utils import convert_uuid, jsonb_to_dict

if TYPE_CHECKING:
    from melting.core.models.entities import (
        ContactTracking,
        Interview,
        Job,
        JobActivity,
        JobTracking,
    )

__all__ = [
    "ApplicationDraft",
    "JobDetailsExtraction",
    "SalaryInfo",
    "ExperienceYears",
    "CompanySearchResult",
    "TrackedJobsResponse",
    "TrackedContactsResponse",
    "TrackedCompaniesResponse",
    "Conversation",
    "OutreachInbox",
    "JobTrackingDetails",
    "JobCompanyInfo",
    "JobActivityResponse",
    "ContactTrackingInfo",
    "ContactCompanyInfo",
    "ContactActivityResponse",
    "JobStats",
    "ContactStats",
    "ConversationMessage",
    "ConversationThread",
    "PendingDraftContact",
    "PendingDraftSequence",
    "TimelineActivity",
    "ContactThread",
    "InboxProcessingResult",
    "SendResult",
    "DraftResult",
    "InboxReply",
    "ResumeUploadResponse",
    "ResumeInfo",
    "GmailInfo",
    "ProfileStatus",
    "InterviewResponse",
    "InterviewListResponse",
    "PursuitStatus",
    "InterestLevel",
    "SequenceResponse",
    "EnrollmentResult",
    "AdvanceResult",
    "OutreachMessageResponse",
    "OutreachTemplateResponse",
    "ApplicationResponse",
    "ResearchReport",
    "CompanyEnrichment",
    "CompanyResearchReport",
    "FundingSignal",
    "HiringSignal",
    "NewsSignalItem",
    "CompanySignals",
    "JobEnrichment",
    "ContactEnrichment",
    "ResumeData",
    "WorkHistoryItem",
    "ProfileWho",
    "ProfileWhat",
    "ProfileHow",
    "ProfileWhy",
    "ProfileMeta",
    "UserProfileData",
    "OfferDetails",
    "SequenceStepData",
    "FullTrackedJob",
    "TrackedContactWithDetails",
    "TrackedContactListItem",
    "TrackedCompanyWithDetails",
    "TrackedCompanyWithStats",
    "PendingDraft",
]

InterestLevel = Literal["interested", "priority", "paused", "not_interested"]


class SalaryInfo(BaseModel):
    """Salary information extracted from job listing."""
    min: Optional[int] = Field(None, description="Minimum salary in local currency")
    max: Optional[int] = Field(None, description="Maximum salary in local currency")
    currency: str = Field("USD", description="Currency code (e.g., USD, EUR, GBP)")


class ExperienceYears(BaseModel):
    """Experience requirements in years."""
    min: Optional[int] = Field(None, description="Minimum years of experience required")
    max: Optional[int] = Field(None, description="Maximum years of experience (if range given)")


class JobDetailsExtraction(BaseModel):
    """Structured extraction result from a job listing."""
    description: str = Field(
        ...,
        description="Full job description text, cleaned of HTML/formatting artifacts"
    )
    requirements: List[str] = Field(
        default_factory=list,
        description="List of job requirements (skills, qualifications, experience)"
    )
    salary: Optional[SalaryInfo] = Field(
        None,
        description="Salary information if mentioned"
    )
    experience_years: Optional[ExperienceYears] = Field(
        None,
        description="Years of experience required if mentioned"
    )
    additional_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional structured data extracted from the listing"
    )


class ApplicationDraft(BaseModel):
    """Saved application form data for auto-fill and restore."""
    fill_values: Dict[str, Any] = Field(
        default_factory=dict,
        description="Field ID to value mapping for form auto-fill"
    )
    form_structure: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted form fields structure from extension"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When draft was first created"
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When draft was last updated"
    )


class CompanyEnrichment(BaseModel):
    model_config = ConfigDict(extra='allow')
    estimated_num_employees: Optional[int] = None
    latest_funding_stage: Optional[str] = None
    technologies: Optional[List[Any]] = None
    industry: Optional[str] = None
    founded_year: Optional[int] = None
    phone: Optional[str] = None
    revenue: Optional[Any] = None
    funding_stage: Optional[str] = None
    funding_total: Optional[Any] = None
    employee_count: Optional[int] = None


class CompanyResearchReport(BaseModel):
    model_config = ConfigDict(extra='allow')
    executive_summary: Optional[str] = None
    key_facts: Optional[Any] = None
    leadership: Optional[Any] = None
    products_technology: Optional[Any] = None
    funding_investors: Optional[Any] = None
    customers_use_cases: Optional[Any] = None
    market_competition: Optional[Any] = None
    culture: Optional[Any] = None
    strategic_outlook: Optional[Any] = None
    sources: Optional[List[Any]] = None


class FundingSignal(BaseModel):
    amount: Optional[str] = None
    round: Optional[str] = None
    date: Optional[str] = None
    source: Optional[str] = None
    investors: Optional[List[str]] = None


class HiringSignal(BaseModel):
    open_roles_count: Optional[int] = None
    engineering_roles: Optional[int] = None
    growth_signal: Optional[str] = None
    last_checked: Optional[str] = None


class NewsSignalItem(BaseModel):
    headline: Optional[str] = None
    date: Optional[str] = None
    url: Optional[str] = None
    source: Optional[str] = None


class CompanySignals(BaseModel):
    model_config = ConfigDict(extra='allow')
    funding: Optional[FundingSignal] = None
    hiring: Optional[HiringSignal] = None
    news: Optional[List[NewsSignalItem]] = None


class JobEnrichment(BaseModel):
    model_config = ConfigDict(extra='allow')
    description: Optional[str] = None
    requirements: Optional[List[str]] = None
    benefits: Optional[List[str]] = None
    tech_stack: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    visa_sponsorship: Optional[bool] = None
    equity: Optional[str] = None
    team_size: Optional[str] = None
    reports_to: Optional[str] = None


class ContactEnrichment(BaseModel):
    model_config = ConfigDict(extra='allow')
    phone_numbers: Optional[List[Dict[str, Any]]] = None
    phone: Optional[str] = None


class ResumeData(BaseModel):
    text: Optional[str] = None
    gcs_key: Optional[str] = None
    gcs_bucket: Optional[str] = None
    file_name: Optional[str] = None
    size_bytes: Optional[int] = None
    uploaded_at: Optional[str] = None


class WorkHistoryItem(BaseModel):
    model_config = ConfigDict(extra='allow')
    company: Optional[str] = None
    title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    highlights: Optional[List[str]] = None


class ProfileWho(BaseModel):
    model_config = ConfigDict(extra='allow')
    background: Optional[str] = None
    work_history: Optional[List[WorkHistoryItem]] = None
    top_skills: Optional[List[str]] = None
    experience_years: Optional[int] = None
    seniority: Optional[str] = None
    function: Optional[str] = None


class ProfileWhat(BaseModel):
    model_config = ConfigDict(extra='allow')
    target_roles: Optional[List[str]] = None
    min_salary: Optional[int] = None
    remote_preference: Optional[str] = None
    locations: Optional[List[str]] = None
    company_stages: Optional[List[str]] = None
    company_sizes: Optional[List[str]] = None
    industries: Optional[List[str]] = None


class ProfileHow(BaseModel):
    model_config = ConfigDict(extra='allow')
    pitch: Optional[str] = None
    differentiators: Optional[List[str]] = None
    tone: Optional[str] = None


class ProfileWhy(BaseModel):
    model_config = ConfigDict(extra='allow')
    goals: Optional[List[str]] = None
    values: Optional[List[str]] = None


class ProfileMeta(BaseModel):
    model_config = ConfigDict(extra='allow')
    last_edited_at: Optional[str] = None


class UserProfileData(BaseModel):
    model_config = ConfigDict(extra='allow')
    WHO: Optional[ProfileWho] = None
    WHAT: Optional[ProfileWhat] = None
    HOW: Optional[ProfileHow] = None
    WHY: Optional[ProfileWhy] = None
    META: Optional[ProfileMeta] = None


class OfferDetails(BaseModel):
    model_config = ConfigDict(extra='allow')
    salary: Optional[Any] = None
    equity: Optional[str] = None
    bonus: Optional[Any] = None
    start_date: Optional[str] = None
    deadline: Optional[str] = None
    notes: Optional[str] = None


class SequenceStepData(BaseModel):
    step_number: int
    delay_days: int = 0
    template_id: Optional[str] = None
    subject_override: Optional[str] = None
    description: Optional[str] = None


class CompanySearchResult(BaseModel):
    """Company search result - either from local DB or Apollo."""
    id: Optional[str] = None
    name: str
    domain: Optional[str] = None
    source: Literal["local", "apollo"]

    website: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None

    apollo_id: Optional[str] = None

    career_page_url: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_company(
        cls, company: Any, source: Literal["local", "apollo"] = "local"
    ) -> "CompanySearchResult":
        return cls(
            id=company.id,
            name=company.name,
            domain=company.domain,
            source=source,
            website=company.website,
            logo_url=company.logo_url,
            description=company.description,
            industry=company.industry,
            company_size=company.company_size,
            location=company.location,
            apollo_id=company.apollo_id,
            career_page_url=company.career_page_url,
            enrichment=company.enrichment.model_dump() if company.enrichment else None,
            enriched_at=company.enriched_at,
            created_at=company.created_at,
            updated_at=company.updated_at,
        )

    @classmethod
    def from_apollo_dict(cls, data: Dict[str, Any]) -> "CompanySearchResult":
        estimated_employees = data.get("estimated_num_employees")
        return cls(
            id=data.get("id"),
            name=data["name"],
            domain=data.get("domain"),
            source="apollo",
            website=data.get("website_url"),
            logo_url=data.get("logo_url"),
            description=data.get("short_description"),
            industry=data.get("industry"),
            company_size=str(estimated_employees) if estimated_employees else None,
            location=data.get("city"),
            apollo_id=data.get("id"),
        )


class JobTrackingDetails(BaseModel):
    """Nested tracking details for FullTrackedJob."""
    status: str
    applied_at: Optional[str] = None
    notes: Optional[str] = None
    offer_details: Optional[Dict[str, Any]] = None
    form_url: Optional[str] = None
    application_state: Optional[str] = None
    application_submitted_at: Optional[str] = None
    application_draft: Optional[Dict[str, Any]] = None
    application_error: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class JobCompanyInfo(BaseModel):
    """Nested company info for FullTrackedJob."""
    id: str
    name: str
    domain: Optional[str] = None
    logo_url: Optional[str] = None


class JobActivityResponse(BaseModel):
    """Response model for job activity."""
    id: str
    user_id: str
    job_id: str
    contact_id: Optional[str] = None
    activity_type: str
    title: str
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    occurred_at: Optional[str] = None
    created_at: Optional[str] = None

    @classmethod
    def from_activity(cls, activity: Any) -> "JobActivityResponse":
        return cls(
            id=activity.id,
            user_id=activity.user_id,
            job_id=activity.job_id,
            contact_id=activity.contact_id,
            activity_type=activity.activity_type,
            title=activity.title,
            notes=activity.notes,
            metadata=activity.metadata,
            occurred_at=activity.occurred_at.isoformat() if activity.occurred_at else None,
            created_at=activity.created_at.isoformat() if activity.created_at else None,
        )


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
    linkedin_outreach_status: Optional[str] = None
    linkedin_connect_sent_at: Optional[str] = None


class ContactCompanyInfo(BaseModel):
    """Nested company info for TrackedContactWithDetails."""
    id: str
    name: str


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
    def from_activity(cls, activity: Any) -> "ContactActivityResponse":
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


class JobStats(BaseModel):
    """Job statistics for a company pursuit."""
    total: int = 0
    by_status: Dict[str, int] = {}


class ContactStats(BaseModel):
    """Contact statistics for a company pursuit."""
    total: int = 0
    enrolled: int = 0
    by_temperature: Dict[str, int] = {}


class ConversationMessage(BaseModel):
    """A single message in a conversation thread."""
    direction: str
    body: str
    sent_at: Optional[str] = None
    subject: Optional[str] = None


class ConversationThread(BaseModel):
    """A Gmail thread in a conversation."""
    external_thread_id: Optional[str] = None
    subject: str
    last_activity: Optional[str] = None
    messages: List[ConversationMessage]


class PendingDraftContact(BaseModel):
    """Contact info nested in pending draft."""
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    company_name: Optional[str] = None


class PendingDraftSequence(BaseModel):
    """Sequence info nested in pending draft."""
    name: str
    step: int
    total_steps: int


class TrackedJobsResponse(BaseModel):
    """Response for paginated tracked jobs list with counts."""
    jobs: List[Dict[str, Any]]
    total_count: int
    status_counts: Dict[str, int]


class TrackedContactsResponse(BaseModel):
    """Response for paginated tracked contacts list with counts."""
    contacts: List[Any]
    total_count: int
    temperature_counts: Dict[str, int]


class TrackedCompaniesResponse(BaseModel):
    """Response for paginated tracked companies list with counts."""
    companies: List[Dict[str, Any]]
    total_count: int
    interest_counts: Dict[str, int]


class Conversation(BaseModel):
    """Returned by outreach_manager.get_conversation()."""
    threads: List[ConversationThread]
    total_messages: int


class OutreachInbox(BaseModel):
    """Returned by outreach_manager.get_outreach_inbox()."""
    pending_drafts: List[Dict[str, Any]]
    new_replies: List["InboxReply"]
    draft_count: int
    reply_count: int


class TimelineActivity(BaseModel):
    """Activity item in a company timeline."""
    id: str
    user_id: str
    source: Literal["job", "contact"]

    job_id: Optional[str] = None
    contact_id: Optional[str] = None

    activity_type: str
    title: str
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    occurred_at: datetime
    created_at: datetime

    @field_validator("id", "user_id", "job_id", "contact_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any], source: Literal["job", "contact"]) -> "TimelineActivity":
        return cls(source=source, **row)

    class Config:
        from_attributes = True


class ContactThread(BaseModel):
    """Gmail thread for thread picker UI."""
    external_thread_id: str
    subject: Optional[str] = None
    last_message_at: datetime


class InboxProcessingResult(BaseModel):
    """Result from processing inbox for responses."""
    responses_detected: int = 0
    contacts_processed: List[str] = []


class SendResult(BaseModel):
    """Returned by outreach_manager.send_message()."""
    message_id: str
    external_message_id: Optional[str] = None
    sent_at: Optional[datetime] = None
    message_type: str


class DraftResult(BaseModel):
    """Returned by outreach_manager.save_draft()."""
    draft_id: str
    draft_type: str
    contact_id: str
    contact_name: str
    subject: Optional[str] = None


class InboxReply(BaseModel):
    """A contact who replied and needs follow-up."""
    contact_id: str
    contact_name: str
    company_name: Optional[str] = None
    email: str
    last_response_at: datetime


class ResumeUploadResponse(BaseModel):
    """Response from resume upload operation."""
    filename: str
    size_bytes: int
    extracted_chars: int
    download_url: str


class ResumeInfo(BaseModel):
    """Resume metadata response."""
    file_name: str
    size_bytes: int
    uploaded_at: Optional[str] = None
    download_url: str


class GmailInfo(BaseModel):
    """Gmail connection info response."""
    gmail_email: str


class ProfileStatus(BaseModel):
    """Profile completeness status for onboarding wizard."""
    profile_complete: bool
    missing_fields: List[str]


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
    def from_interview(cls, interview: Any) -> "InterviewResponse":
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


class PursuitStatus(BaseModel):
    """Full pursuit status at a company."""
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    jobs: JobStats
    contacts: ContactStats
    tracked_at: datetime

    @field_validator("company_id", mode="before")
    @classmethod
    def convert_uuid_field(cls, v):
        return convert_uuid(v)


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
    def from_sequence(cls, sequence: Any) -> "SequenceResponse":
        return cls(
            id=sequence.id,
            user_id=sequence.user_id,
            company_id=sequence.company_id,
            name=sequence.name,
            status=sequence.status,
            steps=[step.model_dump() for step in sequence.steps],
            created_at=sequence.created_at,
            updated_at=sequence.updated_at,
        )


@dataclass
class EnrollmentResult:
    """Returned by SequenceManager.enroll_contact with step metadata."""
    tracking: "ContactTracking"
    template_id: str
    step_number: int


@dataclass
class AdvanceResult:
    """Returned by SequenceManager.advance_step with step metadata."""
    tracking: "ContactTracking"
    exhausted: bool
    template_id: Optional[str] = None
    step_number: Optional[int] = None


class OutreachMessageResponse(BaseModel):
    """Response model for outreach message operations."""
    id: str
    user_id: str
    contact_id: str
    sequence_id: Optional[str] = None
    template_id: Optional[str] = None
    channel: str
    direction: str
    subject: Optional[str] = None
    body: str
    attachments: Optional[List[Dict[str, Any]]] = None
    external_message_id: Optional[str] = None
    external_thread_id: Optional[str] = None
    sequence_step: Optional[int] = None
    status: str
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    bounce_type: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_message(cls, message: Any) -> "OutreachMessageResponse":
        return cls(
            id=message.id,
            user_id=message.user_id,
            contact_id=message.contact_id,
            sequence_id=message.sequence_id,
            template_id=message.template_id,
            channel=message.channel,
            direction=message.direction,
            subject=message.subject,
            body=message.body,
            attachments=message.attachments,
            external_message_id=message.external_message_id,
            external_thread_id=message.external_thread_id,
            sequence_step=message.sequence_step,
            status=message.status,
            sent_at=message.sent_at,
            delivered_at=message.delivered_at,
            opened_at=message.opened_at,
            replied_at=message.replied_at,
            bounce_type=message.bounce_type,
            error_message=message.error_message,
            created_at=message.created_at,
            updated_at=message.updated_at,
        )


class OutreachTemplateResponse(BaseModel):
    """Response model for template operations."""
    id: str
    user_id: str
    name: str
    channel: str
    category: Optional[str] = None
    subject: Optional[str] = None
    body: str
    variables: List[str]
    attach_resume: bool
    times_used: int
    last_used_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_template(cls, template: Any) -> "OutreachTemplateResponse":
        return cls(
            id=template.id,
            user_id=template.user_id,
            name=template.name,
            channel=template.channel,
            category=template.category,
            subject=template.subject,
            body=template.body,
            variables=template.variables or [],
            attach_resume=template.attach_resume,
            times_used=template.times_used,
            last_used_at=template.last_used_at,
            created_at=template.created_at,
            updated_at=template.updated_at,
        )


class ApplicationResponse(BaseModel):
    """Response model for application operations."""
    id: str
    email: str
    name: str
    linkedin_url: Optional[str] = None
    job_search_stage: str
    urgency: str
    current_status: str
    referral_source: Optional[str] = None
    additional_info: Optional[str] = None
    ip_address: Optional[str] = None
    status: str
    admin_notes: Optional[str] = None
    reviewed_at: Optional[str] = None
    reviewed_by: Optional[str] = None
    created_at: Optional[str] = None

    @classmethod
    def from_application(cls, application: Any) -> "ApplicationResponse":
        return cls(
            id=application.id,
            email=application.email,
            name=application.name,
            linkedin_url=application.linkedin_url,
            job_search_stage=application.job_search_stage,
            urgency=application.urgency,
            current_status=application.current_status,
            referral_source=application.referral_source,
            additional_info=application.additional_info,
            ip_address=application.ip_address,
            status=application.status,
            admin_notes=application.admin_notes,
            reviewed_at=application.reviewed_at.isoformat() if application.reviewed_at else None,
            reviewed_by=application.reviewed_by,
            created_at=application.created_at.isoformat() if application.created_at else None,
        )


class ResearchReport(BaseModel):
    """Company research report."""
    company_id: str
    report: Dict[str, Any]
    generated_at: datetime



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
    interviews: list[InterviewResponse] = []

    @classmethod
    def from_job_and_tracking(
        cls,
        job: Job,
        tracking: JobTracking,
        company: Optional[Any],
        activities: list[JobActivity],
        interviews: Optional[list["Interview"]] = None,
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
            enrichment=job.enrichment.model_dump() if job.enrichment else None,
            enrichment_status=job.enrichment_status,
            enriched_at=job.enriched_at.isoformat() if job.enriched_at else None,
            created_at=job.created_at.isoformat() if job.created_at else None,
            updated_at=job.updated_at.isoformat() if job.updated_at else None,
            tracking=JobTrackingDetails(
                status=tracking.status,
                applied_at=tracking.applied_at.isoformat() if tracking.applied_at else None,
                notes=tracking.notes,
                offer_details=tracking.offer.model_dump() if tracking.offer else None,
                form_url=tracking.form_url,
                application_state=tracking.application_state,
                application_submitted_at=tracking.application_submitted_at.isoformat() if tracking.application_submitted_at else None,
                application_draft=tracking.application_draft.model_dump() if tracking.application_draft else None,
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
            interviews=[InterviewResponse.from_interview(i) for i in (interviews or [])],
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
    def from_row(cls, row: Dict[str, Any]) -> TrackedContactWithDetails:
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
    def from_row(cls, row: Dict[str, Any]) -> TrackedContactListItem:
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
    def from_row(cls, row: Dict[str, Any]) -> TrackedCompanyWithDetails:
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
    def from_row(cls, row: Dict[str, Any]) -> TrackedCompanyWithStats:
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
    def from_row(cls, row: Dict[str, Any]) -> PendingDraft:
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
