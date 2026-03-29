"""
MCP Response Models

All MCP tool response models that expose essential fields to the agent.
These hide internal system fields, pipeline statuses, and third-party IDs.

Models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.models.entities import (
    Company,
    CompanyTracking,
    Contact,
    ContactTracking,
    FullTrackedJob,
    Interview,
    Job,
    JobTracking,
    OutreachTemplate,
    PendingDraft,
    Sequence,
    TrackedCompanyWithStats,
    TrackedContactListItem,
    TrackedContactWithDetails,
)
from melting.core.models.schemas import (
    CompanySearchResult,
    InterviewResponse,
    PursuitStatus,
)

__all__ = [
    # Formatting utilities
    "format_salary_range",
    "format_date",
    "truncate",
    # Job models
    "JobSummary",
    "JobDetail",
    "JobTrackingResult",
    "JobListResult",
    "CompanyJobsResult",
    "JobUntrackResult",
    "JobDetailsUpdateResult",
    "JobPostingContent",
    "JobDiscoveryStatusResult",
    "JobErrorResult",
    "SaveExtractedJobsResult",
    # Contact models
    "ContactSummary",
    "ContactDetail",
    "ContactTrackingResult",
    "ContactListResult",
    "ContactUntrackResult",
    "ContactDiscoveryStatusResult",
    "ContactErrorResult",
    # Company models
    "CompanySummary",
    "CompanyDetail",
    "TrackedCompanySummary",
    "CompanyTrackingResult",
    "JobInPursuit",
    "ContactInPursuit",
    "PursuitSummary",
    "CompanyListResult",
    "TrackedCompanyListResult",
    "CompanyUntrackResult",
    "CompanyReportResult",
    "ReportPromptResult",
    "SaveReportResult",
    "CompanyErrorResult",
    "NewsArticleSummary",
    "NewsListResult",
    "SaveNewsTldrResult",
    # Sequence models
    "SequenceDetail",
    "EnrollmentSummary",
    "EnrollmentResult",
    "EnrolledContactListResult",
    "SequenceNotFoundResult",
    "SequenceErrorResult",
    # Outreach models
    "TemplateSummary",
    "PendingDraftSummary",
    "ThreadSummary",
    "TemplateListResult",
    "DraftSaveResult",
    "EmailSendResult",
    "OutreachInboxResult",
    "ConversationResult",
    # Interview models
    "InterviewSummary",
    "InterviewDetail",
    "InterviewListResult",
    "InterviewResult",
    # User models
    "UserProfile",
    "ResumeTextResult",
    "ProfileUpdateResult",
    # Application models
    "ExtensionStatusResult",
    "FormInput",
    "SubmitButton",
    "FormExtractionResult",
    "FieldFillResult",
    "FormFillResult",
    "CoverLetterContextResult",
    "SaveCoverLetterResult",
    "ResumeContextResult",
    "SaveTailoredResumeResult",
    "SubmitResult",
    # Signal models
    "SignalListResult",
    "HotCompanyListResult",
    "PendingSignalCreatedResult",
    "PendingSignalDuplicateResult",
    "PendingSignalListResult",
    "ResolveResult",
    "SignalCreatedResult",
    "SignalDuplicateResult",
]


def format_salary_range(
    salary_min: Optional[int],
    salary_max: Optional[int],
    currency: str = "USD",
) -> Optional[str]:
    """Format salary range as human-readable string."""
    if not salary_min and not salary_max:
        return None

    if salary_min and salary_max:
        return f"{currency} {salary_min:,} - {salary_max:,}"
    elif salary_min:
        return f"{currency} {salary_min:,}+"
    else:
        return f"Up to {currency} {salary_max:,}"


def format_date(dt: Optional[datetime | str]) -> Optional[str]:
    """Format datetime as YYYY-MM-DD date string."""
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt[:10]
    return dt.strftime("%Y-%m-%d")


def truncate(text: Optional[str], max_length: int = 100) -> Optional[str]:
    """Truncate text to max length with ellipsis."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


class JobSummary(BaseModel):
    """Slim job for list views."""
    job_id: str
    title: str
    company: str
    company_id: str
    location: Optional[str] = None
    remote_policy: Optional[str] = None
    seniority: Optional[str] = None
    salary_range: Optional[str] = None
    application_url: str
    discovered_at: Optional[str] = None
    status: Optional[str] = None
    applied_at: Optional[str] = None

    @classmethod
    def from_tracked_dict(cls, data: Dict[str, Any]) -> "JobSummary":
        salary_range = format_salary_range(
            data.get("salary_min"),
            data.get("salary_max"),
        )
        applied_at = format_date(data.get("applied_at"))
        discovered_at = format_date(data.get("discovered_at"))

        return cls(
            job_id=data["job_id"],
            title=data["title"],
            company=data["company_name"],
            company_id=data["company_id"],
            location=data.get("location"),
            remote_policy=data.get("remote_policy"),
            seniority=data.get("seniority"),
            salary_range=salary_range,
            application_url=data["application_url"],
            discovered_at=discovered_at,
            status=data.get("status"),
            applied_at=applied_at,
        )

    @classmethod
    def from_job(cls, job: Job, company_name: str) -> "JobSummary":
        salary_range = format_salary_range(
            job.salary_min,
            job.salary_max,
            job.salary_currency or "USD",
        )

        return cls(
            job_id=job.id,
            title=job.title,
            company=company_name,
            company_id=job.company_id,
            location=job.location,
            remote_policy=job.remote_policy,
            seniority=job.seniority,
            salary_range=salary_range,
            application_url=job.application_url,
            discovered_at=format_date(job.discovered_at),
            status=None,
            applied_at=None,
        )


class JobDetail(BaseModel):
    """Full job details for single-job views."""
    job_id: str
    title: str
    company: str
    company_id: str
    location: Optional[str] = None
    remote_policy: Optional[str] = None
    seniority: Optional[str] = None
    department: Optional[str] = None
    salary_range: Optional[str] = None
    application_url: str

    description: Optional[str] = None
    requirements: List[str] = []

    status: Optional[str] = None
    applied_at: Optional[str] = None
    interview_date: Optional[str] = None
    notes: Optional[str] = None
    offer: Optional[Dict[str, Any]] = None

    @classmethod
    def from_full_tracked_job(cls, job: FullTrackedJob) -> "JobDetail":
        salary_range = format_salary_range(
            job.salary_min,
            job.salary_max,
            job.salary_currency or "USD",
        )

        description = None
        requirements: List[str] = []
        if job.enrichment:
            description = job.enrichment.get("description")
            if "requirements" in job.enrichment:
                requirements = job.enrichment["requirements"]

        applied_at = job.tracking.applied_at[:10] if job.tracking.applied_at else None
        interview_date = job.tracking.interview_date[:10] if job.tracking.interview_date else None

        return cls(
            job_id=job.id,
            title=job.title,
            company=job.company.name,
            company_id=job.company_id,
            location=job.location,
            remote_policy=job.remote_policy,
            seniority=job.seniority,
            department=job.department,
            salary_range=salary_range,
            application_url=job.application_url,
            description=description,
            requirements=requirements,
            status=job.tracking.status,
            applied_at=applied_at,
            interview_date=interview_date,
            notes=job.tracking.notes,
            offer=job.tracking.offer_details,
        )


class JobTrackingResult(BaseModel):
    """Result of track/update operations."""
    job_id: str
    status: str
    message: str

    @classmethod
    def from_tracking(cls, tracking: JobTracking, message: str) -> "JobTrackingResult":
        return cls(
            job_id=tracking.job_id,
            status=tracking.status,
            message=message,
        )


class JobListResult(BaseModel):
    """Result of listing tracked jobs."""
    jobs: List[JobSummary]
    count: int


class CompanyJobsResult(BaseModel):
    """Result of listing jobs at a company."""
    jobs: List[JobSummary]
    count: int
    last_discovered_at: Optional[str] = None


class JobUntrackResult(BaseModel):
    """Result of untrack operations."""
    success: bool
    message: str


class JobDetailsUpdateResult(BaseModel):
    """Result of updating job details (enrichment)."""
    success: bool
    job_id: str
    enrichment_status: str
    fields_saved: List[str]


class JobPostingContent(BaseModel):
    """Content fetched from a job posting URL."""
    content: str
    content_type: str
    source: str
    title: Optional[str] = None
    location: Optional[str] = None


class JobDiscoveryStatusResult(BaseModel):
    """Status of an async discovery operation."""
    status: str
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    message: Optional[str] = None
    contacts_found: Optional[int] = None


class JobErrorResult(BaseModel):
    """Error response for job operations."""
    error: str


class SaveExtractedJobsResult(BaseModel):
    """Result of saving manually extracted jobs."""
    success: bool
    jobs_saved: int
    company_id: str
    company_name: str
    message: str


class ContactSummary(BaseModel):
    """Slim contact for list views."""
    contact_id: str
    name: str
    title: Optional[str] = None
    company: str
    company_id: str
    email: Optional[str] = None
    discovered_at: Optional[str] = None
    temperature: str
    starred: bool
    tags: List[str]
    times_contacted: int
    last_contact: Optional[str] = None

    @classmethod
    def from_tracked_list_item(cls, contact: TrackedContactListItem) -> "ContactSummary":
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.contact_id,
            name=name,
            title=contact.title,
            company=contact.company_name,
            company_id=contact.company_id,
            email=contact.email,
            discovered_at=None,
            temperature=contact.temperature or "cold",
            starred=contact.is_starred or False,
            tags=contact.tags or [],
            times_contacted=0,
            last_contact=None,
        )

    @classmethod
    def from_contact(cls, contact: Contact, company_name: str) -> "ContactSummary":
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=company_name,
            company_id=contact.company_id,
            email=contact.email,
            discovered_at=format_date(contact.discovered_at),
            temperature="cold",
            starred=False,
            tags=[],
            times_contacted=0,
            last_contact=None,
        )


class ContactDetail(BaseModel):
    """Full contact details for single-contact views."""
    contact_id: str
    name: str
    title: Optional[str] = None
    company: str
    company_id: str
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None

    temperature: str
    starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool

    times_contacted: int
    last_contact: Optional[str] = None
    last_response: Optional[str] = None

    enrolled: bool
    enrollment_status: Optional[str] = None

    @classmethod
    def from_tracked_with_details(cls, contact: TrackedContactWithDetails) -> "ContactDetail":
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=contact.company.name,
            company_id=contact.company.id,
            email=contact.email,
            phone=None,
            linkedin_url=contact.linkedin_url,
            temperature=contact.tracking.warmth or "cold",
            starred=False,
            notes=contact.tracking.notes,
            tags=[],
            how_we_met=None,
            can_refer_me=False,
            times_contacted=0,
            last_contact=contact.tracking.last_contact_at,
            last_response=contact.tracking.last_response_at,
            enrolled=contact.tracking.is_enrolled,
            enrollment_status=contact.tracking.status if contact.tracking.is_enrolled else None,
        )

    @classmethod
    def from_contact(cls, contact: Contact, company_name: str) -> "ContactDetail":
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        phone = None
        if contact.enrichment and isinstance(contact.enrichment, dict):
            if "phone_numbers" in contact.enrichment and contact.enrichment["phone_numbers"]:
                first_phone = contact.enrichment["phone_numbers"][0]
                if "number" in first_phone:
                    phone = first_phone["number"]
            if not phone and "phone" in contact.enrichment:
                phone = contact.enrichment["phone"]

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=company_name,
            company_id=contact.company_id,
            email=contact.email,
            phone=phone,
            linkedin_url=contact.linkedin_url,
            temperature="cold",
            starred=False,
            notes=None,
            tags=[],
            how_we_met=None,
            can_refer_me=False,
            times_contacted=0,
            last_contact=None,
            last_response=None,
            enrolled=False,
            enrollment_status=None,
        )


class ContactTrackingResult(BaseModel):
    """Result of track/update operations."""
    contact_id: str
    temperature: str
    starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool
    enrolled: bool
    message: str

    @classmethod
    def from_tracking(cls, tracking: ContactTracking, message: str) -> "ContactTrackingResult":
        return cls(
            contact_id=tracking.contact_id,
            temperature=tracking.temperature,
            starred=tracking.is_starred,
            notes=tracking.notes,
            tags=tracking.tags or [],
            how_we_met=tracking.how_we_met,
            can_refer_me=tracking.can_refer_me,
            enrolled=tracking.is_enrolled,
            message=message,
        )


class ContactListResult(BaseModel):
    """Result of listing contacts (tracked or discovered)."""
    contacts: List[ContactSummary]
    count: int


class ContactUntrackResult(BaseModel):
    """Result of untrack operations."""
    success: bool
    message: str


class ContactDiscoveryStatusResult(BaseModel):
    """Status of an async contact discovery operation."""
    status: str
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    message: Optional[str] = None
    contacts_found: Optional[int] = None


class ContactErrorResult(BaseModel):
    """Error response for contact operations."""
    error: str


class CompanySummary(BaseModel):
    """Slim company for list views and search results."""
    company_id: str
    name: str
    domain: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    source: Optional[str] = None

    @classmethod
    def from_search_result(cls, result: CompanySearchResult) -> "CompanySummary":
        return cls(
            company_id=result.id or result.apollo_id or "",
            name=result.name,
            domain=result.domain,
            industry=result.industry,
            size=result.company_size,
            location=result.location,
            logo_url=result.logo_url,
            source=result.source,
        )

    @classmethod
    def from_company(cls, company: Company) -> "CompanySummary":
        return cls(
            company_id=company.id,
            name=company.name,
            domain=company.domain,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            logo_url=company.logo_url,
            source="local",
        )


class CompanyDetail(BaseModel):
    """Full company details for single-company views."""
    company_id: str
    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_url: Optional[str] = None

    description: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None

    employee_count: Optional[int] = None
    funding_stage: Optional[str] = None
    tech_stack: List[str] = []

    @classmethod
    def from_company(cls, company: Company) -> "CompanyDetail":
        enrichment = company.enrichment or {}
        employee_count = enrichment.get("estimated_num_employees")
        funding_stage = enrichment.get("latest_funding_stage")

        tech_stack = []
        if enrichment.get("technologies"):
            tech_stack = [t.get("name") for t in enrichment["technologies"] if t.get("name")][:10]

        return cls(
            company_id=company.id,
            name=company.name,
            domain=company.domain,
            website=company.website,
            career_page_url=company.career_page_url,
            logo_url=company.logo_url,
            description=company.description,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            employee_count=employee_count,
            funding_stage=funding_stage,
            tech_stack=tech_stack,
        )


class TrackedCompanySummary(BaseModel):
    """Tracked company summary for list views."""
    company_id: str
    name: str
    domain: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None

    interest_level: str
    notes: Optional[str] = None

    jobs_count: int = 0
    contacts_count: int = 0

    @classmethod
    def from_tracked_with_stats(cls, company: TrackedCompanyWithStats) -> "TrackedCompanySummary":
        return cls(
            company_id=company.company_id,
            name=company.name,
            domain=company.domain,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            logo_url=company.logo_url,
            interest_level=company.interest_level,
            notes=company.notes,
            jobs_count=company.jobs_count,
            contacts_count=company.contacts_count,
        )


class CompanyTrackingResult(BaseModel):
    """Result of track/update operations."""
    company_id: str
    interest_level: str
    notes: Optional[str] = None
    message: str

    @classmethod
    def from_tracking(cls, tracking: CompanyTracking, message: str) -> "CompanyTrackingResult":
        """Create from CompanyTracking entity."""
        return cls(
            company_id=tracking.company_id,
            interest_level=tracking.interest_level,
            notes=tracking.notes,
            message=message,
        )


class JobInPursuit(BaseModel):
    """Slim job info for pursuit status."""
    job_id: str
    title: str
    status: str


class ContactInPursuit(BaseModel):
    """Slim contact info for pursuit status."""
    contact_id: str
    name: str
    temperature: str


class PursuitSummary(BaseModel):
    """Pursuit status summary for a company."""
    company_id: str
    interest_level: str
    jobs_total: int = 0
    jobs_by_status: Dict[str, int] = {}
    contacts_total: int = 0
    contacts_enrolled: int = 0
    contacts_by_temperature: Dict[str, int] = {}

    @classmethod
    def from_pursuit_status(cls, status: PursuitStatus) -> "PursuitSummary":
        return cls(
            company_id=status.company_id,
            interest_level=status.interest_level,
            jobs_total=status.jobs.total,
            jobs_by_status=status.jobs.by_status,
            contacts_total=status.contacts.total,
            contacts_enrolled=status.contacts.enrolled,
            contacts_by_temperature=status.contacts.by_temperature,
        )


class CompanyListResult(BaseModel):
    """Result of searching companies."""
    companies: List[CompanySummary]
    count: int


class TrackedCompanyListResult(BaseModel):
    """Result of listing tracked companies."""
    companies: List[TrackedCompanySummary]
    count: int


class CompanyUntrackResult(BaseModel):
    """Result of untrack operations."""
    success: bool
    message: str


class CompanyReportResult(BaseModel):
    """Result of getting a company research report."""
    exists: bool
    report: Optional[Dict[str, Any]] = None
    company_name: str
    generated_at: Optional[str] = None
    hint: Optional[str] = None


class ReportPromptResult(BaseModel):
    """Result of getting a report generation prompt."""
    prompt: str
    company_id: str
    company_name: str


class SaveReportResult(BaseModel):
    """Result of saving a company report."""
    success: bool
    company_id: str


class CompanyErrorResult(BaseModel):
    """Error response for company operations."""
    error: str


class NewsArticleSummary(BaseModel):
    """News article summary for list views."""
    article_id: str
    article_url: str
    headline: Optional[str] = None
    tldr: Optional[str] = None
    published_date: Optional[str] = None

    @classmethod
    def from_news_article(cls, article) -> "NewsArticleSummary":
        return cls(
            article_id=article.id,
            article_url=article.article_url,
            headline=article.headline,
            tldr=article.tldr,
            published_date=article.published_date.isoformat() if article.published_date else None,
        )


class NewsListResult(BaseModel):
    """Result of getting company news."""
    articles: List[NewsArticleSummary]
    count: int
    company_id: str


class CulturePageContent(BaseModel):
    """A single scraped culture page."""
    source: str
    url: str
    content: str


class CulturePagesResult(BaseModel):
    """Result of getting scraped culture pages for a company."""
    company_id: str
    company_name: str
    status: Optional[str] = None
    pages: Optional[List[CulturePageContent]] = None
    scraped_at: Optional[str] = None
    has_existing_review: bool = False
    hint: Optional[str] = None


class SaveCultureReviewResult(BaseModel):
    """Result of saving a culture review."""
    success: bool
    company_id: str


class SaveNewsTldrResult(BaseModel):
    """Result of saving a news TLDR."""
    success: bool
    article_id: str
    company_id: str
    article_url: str


class SequenceDetail(BaseModel):
    """Sequence details for viewing and creating sequences."""
    sequence_id: str
    user_id: str
    company_id: str
    name: str
    status: str
    steps: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_sequence(cls, sequence: Sequence) -> "SequenceDetail":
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
    """Enrolled contact summary."""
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
        return cls(
            contact_id=data["contact_id"],
            first_name=data.get("first_name"),
            last_name=data.get("last_name"),
            email=data.get("email"),
            temperature=data["temperature"],
            is_starred=data["is_starred"],
            is_enrolled=data["is_enrolled"],
            sequence_id=data.get("sequence_id"),
            enrollment_status=data.get("enrollment_status"),
            current_step=data["current_step"],
            next_step_at=data.get("next_step_at"),
            draft_message_id=data.get("draft_message_id"),
            times_contacted=data["times_contacted"],
            last_contacted_at=data.get("last_contacted_at"),
            last_response_at=data.get("last_response_at"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )


class EnrollmentResult(BaseModel):
    """Result of enrollment operations."""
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
    created_at: datetime
    updated_at: datetime
    message: str

    @classmethod
    def from_tracking(cls, tracking: ContactTracking, message: str) -> "EnrollmentResult":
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
            created_at=tracking.created_at,
            updated_at=tracking.updated_at,
            message=message,
        )


class EnrolledContactListResult(BaseModel):
    """Result of listing enrolled contacts."""
    contacts: List[EnrollmentSummary]
    count: int


class SequenceNotFoundResult(BaseModel):
    """Result when sequence is not found."""
    sequence: None = None
    message: str


class SequenceErrorResult(BaseModel):
    """Error response for sequence operations."""
    error: str


class TemplateSummary(BaseModel):
    """Slim template for list views."""
    template_id: str
    name: str
    channel: str
    category: Optional[str] = None
    subject_preview: Optional[str] = None
    times_used: int = 0

    @classmethod
    def from_template(cls, template: OutreachTemplate) -> "TemplateSummary":
        return cls(
            template_id=template.id,
            name=template.name,
            channel=template.channel,
            category=template.category,
            subject_preview=truncate(template.subject, 60),
            times_used=template.times_used,
        )


class PendingDraftSummary(BaseModel):
    """Slim pending draft for approval list."""
    draft_id: str
    contact_id: str
    contact_name: str
    company: Optional[str] = None
    subject: Optional[str] = None
    sequence_name: str
    step_number: int
    total_steps: int

    @classmethod
    def from_pending_draft(cls, draft: PendingDraft) -> "PendingDraftSummary":
        first = draft.contact.first_name or ""
        last = draft.contact.last_name or ""
        contact_name = f"{first} {last}".strip() or "Unknown"

        return cls(
            draft_id=draft.id,
            contact_id=draft.contact_id,
            contact_name=contact_name,
            company=draft.contact.company_name,
            subject=draft.subject,
            sequence_name=draft.sequence.name,
            step_number=draft.sequence.step,
            total_steps=draft.sequence.total_steps,
        )


class ThreadSummary(BaseModel):
    """Thread for reply selection."""
    external_thread_id: str
    subject: Optional[str] = None
    last_message_at: str

    @classmethod
    def from_contact_thread(cls, thread) -> "ThreadSummary":
        return cls(
            external_thread_id=thread.external_thread_id,
            subject=thread.subject,
            last_message_at=format_date(thread.last_message_at),
        )


class TemplateListResult(BaseModel):
    """Result of listing templates."""
    templates: List[TemplateSummary]
    count: int


class DraftSaveResult(BaseModel):
    """Result of saving a message draft."""
    draft_id: str
    draft_type: str
    contact_id: str
    contact_name: str
    subject: Optional[str] = None


class EmailSendResult(BaseModel):
    """Result of sending an email."""
    message_id: str
    external_message_id: Optional[str] = None
    sent_at: Optional[str] = None
    message_type: str


class OutreachInboxResult(BaseModel):
    """Result of getting the outreach inbox."""
    pending_drafts: List[Dict[str, Any]]
    new_replies: List[Dict[str, Any]]
    draft_count: int
    reply_count: int


class ConversationResult(BaseModel):
    """Result of getting a contact conversation."""
    threads: List[Dict[str, Any]]
    total_messages: int


class InterviewSummary(BaseModel):
    """Slim interview for list views."""
    interview_id: str
    company_id: str
    job_id: Optional[str] = None
    scheduled_at: str
    interview_type: str
    round_number: int
    status: str
    location: Optional[str] = None
    duration_minutes: int
    outcome: Optional[str] = None

    @classmethod
    def from_interview(cls, interview: Interview) -> "InterviewSummary":
        return cls(
            interview_id=interview.id,
            company_id=interview.company_id,
            job_id=interview.job_id,
            scheduled_at=interview.scheduled_at.isoformat(),
            interview_type=interview.interview_type,
            round_number=interview.round_number,
            status=interview.status,
            location=interview.location,
            duration_minutes=interview.duration_minutes,
            outcome=interview.outcome,
        )

    @classmethod
    def from_response(cls, resp: InterviewResponse) -> "InterviewSummary":
        """Create from InterviewResponse (manager return type)."""
        return cls(
            interview_id=resp.id,
            company_id=resp.company_id,
            job_id=resp.job_id,
            scheduled_at=resp.scheduled_at,
            interview_type=resp.interview_type,
            round_number=resp.round_number,
            status=resp.status,
            location=resp.location,
            duration_minutes=resp.duration_minutes,
            outcome=resp.outcome,
        )


class InterviewDetail(BaseModel):
    """Full interview details."""
    interview_id: str
    company_id: str
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    scheduled_at: str
    interview_type: str
    round_number: int
    status: str
    location: Optional[str] = None
    duration_minutes: int
    outcome: Optional[str] = None
    outcome_notes: Optional[str] = None
    prep_notes: Optional[str] = None
    notes: Optional[str] = None

    @classmethod
    def from_interview(cls, interview: Interview) -> "InterviewDetail":
        return cls(
            interview_id=interview.id,
            company_id=interview.company_id,
            job_id=interview.job_id,
            contact_id=interview.contact_id,
            scheduled_at=interview.scheduled_at.isoformat(),
            interview_type=interview.interview_type,
            round_number=interview.round_number,
            status=interview.status,
            location=interview.location,
            duration_minutes=interview.duration_minutes,
            outcome=interview.outcome,
            outcome_notes=interview.outcome_notes,
            prep_notes=interview.prep_notes,
            notes=interview.notes,
        )

    @classmethod
    def from_response(cls, resp: InterviewResponse) -> "InterviewDetail":
        """Create from InterviewResponse (manager return type)."""
        return cls(
            interview_id=resp.id,
            company_id=resp.company_id,
            job_id=resp.job_id,
            contact_id=resp.contact_id,
            scheduled_at=resp.scheduled_at,
            interview_type=resp.interview_type,
            round_number=resp.round_number,
            status=resp.status,
            location=resp.location,
            duration_minutes=resp.duration_minutes,
            outcome=resp.outcome,
            outcome_notes=resp.outcome_notes,
            prep_notes=resp.prep_notes,
            notes=resp.notes,
        )


class InterviewListResult(BaseModel):
    """Result of listing interviews."""
    interviews: List[InterviewSummary]
    count: int


class InterviewResult(BaseModel):
    """Result of interview operations (schedule, complete, cancel)."""
    interview_id: str
    status: str
    message: str

    @classmethod
    def from_interview(cls, interview: Interview, message: str) -> "InterviewResult":
        return cls(
            interview_id=interview.id,
            status=interview.status,
            message=message,
        )

    @classmethod
    def from_response(cls, resp: InterviewResponse, message: str) -> "InterviewResult":
        """Create from InterviewResponse (manager return type)."""
        return cls(
            interview_id=resp.id,
            status=resp.status,
            message=message,
        )


class UserProfile(BaseModel):
    """User profile summary (without resume text for efficiency)."""
    name: str
    gmail_email: Optional[str] = None
    phone_number: Optional[str] = None
    profile: Optional[Dict[str, Any]] = None

    @classmethod
    def from_context(
        cls,
        first_name: Optional[str],
        last_name: Optional[str],
        gmail_email: Optional[str],
        phone_number: Optional[str] = None,
        profile: Optional[Dict[str, Any]] = None,
    ) -> "UserProfile":
        first = first_name or ""
        last = last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            name=name,
            gmail_email=gmail_email,
            phone_number=phone_number,
            profile=profile,
        )


class ResumeTextResult(BaseModel):
    """Result of getting user's resume text."""
    resume_text: Optional[str] = None


class ProfileUpdateResult(BaseModel):
    """Result of updating user profile."""
    profile: Dict[str, Any]


class ExtensionStatusResult(BaseModel):
    """Result from checking extension connection status."""
    connected: bool
    error: Optional[str] = None


class FormInput(BaseModel):
    """A single form input extracted from an application page."""
    selector: str
    type: str
    id: Optional[str] = None
    value: Optional[Any] = None
    label: Optional[str] = None
    context: Optional[str] = None
    options: Optional[List[Any]] = None


class SubmitButton(BaseModel):
    """Submit button information."""
    id: Optional[str] = None
    text: str
    selector: Optional[str] = None


class FormExtractionResult(BaseModel):
    """Result from extracting form structure from a job application page."""
    found: bool
    error: Optional[str] = None
    navigated: bool = False
    draft_restored: bool = False
    tab_id: Optional[int] = None
    initial_url: str
    final_url: Optional[str] = None
    inputs: List[FormInput] = []
    submit_button: Optional[SubmitButton] = None

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "FormExtractionResult":
        inputs = []
        raw_inputs = result["inputs"] if "inputs" in result else []
        for inp in raw_inputs:
            inputs.append(FormInput(
                selector=inp["selector"],
                type=inp["type"],
                id=inp.get("id"),
                value=inp.get("value"),
                label=inp.get("label"),
                context=inp.get("context"),
                options=inp.get("options"),
            ))

        submit_button = None
        if result.get("submit_button"):
            sb = result["submit_button"]
            submit_button = SubmitButton(
                id=sb.get("id"),
                text=sb["text"],
                selector=sb.get("selector"),
            )

        return cls(
            found=result["found"],
            error=result.get("error"),
            navigated=result["navigated"] if "navigated" in result else False,
            draft_restored=result["draft_restored"] if "draft_restored" in result else False,
            tab_id=result.get("tab_id"),
            initial_url=result["initial_url"],
            final_url=result.get("final_url"),
            inputs=inputs,
            submit_button=submit_button,
        )


class FieldFillResult(BaseModel):
    """Result of filling a single form field."""
    selector: str
    success: bool
    error: Optional[str] = None


class FormFillResult(BaseModel):
    """Result from filling form fields."""
    success: bool
    results: List[FieldFillResult] = []
    new_fields: List[FormInput] = []
    error: Optional[str] = None

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "FormFillResult":
        results = []
        raw_results = result["results"] if "results" in result else []
        for r in raw_results:
            results.append(FieldFillResult(
                selector=r["selector"],
                success=r["success"],
                error=r.get("error"),
            ))

        new_fields = []
        for inp in result.get("new_fields") or []:
            new_fields.append(FormInput(
                selector=inp["selector"],
                type=inp["type"],
                id=inp.get("id"),
                value=inp.get("value"),
                label=inp.get("label"),
                context=inp.get("context"),
                options=inp.get("options"),
            ))

        return cls(
            success=result["success"] if "success" in result else False,
            results=results,
            new_fields=new_fields,
            error=result.get("error"),
        )


class CoverLetterContextResult(BaseModel):
    """Context for Claude to write a cover letter."""
    job_title: str
    company_name: str
    job_description: Optional[str] = None
    job_requirements: Optional[List[str]] = None
    user_profile: Optional[Dict[str, Any]] = None
    cached_cover_letter: Optional[str] = None
    cached_generated_at: Optional[str] = None


class SaveCoverLetterResult(BaseModel):
    """Result from saving a cover letter."""
    success: bool
    text: str
    generated_at: str
    job_title: str
    company_name: str


class ResumeContextResult(BaseModel):
    """Context for Claude to tailor a resume."""
    job_title: str
    company_name: str
    job_description: Optional[str] = None
    job_requirements: Optional[List[str]] = None
    job_skills: Optional[List[str]] = None
    user_profile: Optional[Dict[str, Any]] = None
    resume_text: Optional[str] = None
    cached_resume: Optional[Dict[str, Any]] = None
    cached_style: Optional[Dict[str, Any]] = None
    cached_generated_at: Optional[str] = None
    available_presets: Optional[List[str]] = None
    profile_preset: Optional[str] = None


class SaveTailoredResumeResult(BaseModel):
    """Result from saving a tailored resume."""
    success: bool
    generated_at: str
    job_title: str
    company_name: str
    section_count: int


class SubmitResult(BaseModel):
    """Result from submitting a job application."""
    success: bool
    confirmation_url: Optional[str] = None
    error: Optional[str] = None

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "SubmitResult":
        return cls(
            success=result["success"],
            confirmation_url=result.get("confirmation_url"),
            error=result.get("error"),
        )


class SignalListResult(BaseModel):
    """Result of querying signals."""
    signals: List[Dict[str, Any]]
    count: int


class HotCompanyListResult(BaseModel):
    """Result of getting hot companies ranked by signal activity."""
    companies: List[Dict[str, Any]]
    count: int


class PendingSignalCreatedResult(BaseModel):
    """Returned when pending signal is created."""
    created: bool = True
    pending_signal_id: str
    company_name: str
    source: str


class PendingSignalDuplicateResult(BaseModel):
    """Returned when pending signal already exists."""
    created: bool = False
    reason: str = "duplicate"
    existing_source_url: str


class PendingSignalListResult(BaseModel):
    """Result of listing pending signals."""
    pending_signals: List[Dict[str, Any]]
    count: int


class ResolveResult(BaseModel):
    """Result of resolving a pending signal."""
    resolved: bool
    signal_id: Optional[str] = None
    pending_signal_id: str
    company_id: str
    promoted: bool = False


class SignalCreatedResult(BaseModel):
    """Returned when signal is successfully created."""
    created: bool = True
    signal_id: str
    company_id: str
    source: str
    title: str


class SignalDuplicateResult(BaseModel):
    """Returned when signal already exists (duplicate)."""
    created: bool = False
    reason: str = "duplicate"
    existing_source_url: str
