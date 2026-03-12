"""
Job Domain Models

Models for job-related operations including:
- Job entity (database model)
- Job tracking entity
- Job activity
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Enums
# =============================================================================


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


class ApplicationDraft(BaseModel):
    """
    Saved application form data for auto-fill and restore.

    Stored in job_tracking.application_draft JSONB column.
    """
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


# =============================================================================
# Entity Models (Database)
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
    listing_removed_at: Optional[datetime] = None  # When job disappeared from career page

    # Dates
    posted_at: Optional[datetime] = None
    discovered_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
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

    # Application automation fields
    form_url: Optional[str] = None  # Actual apply form URL (may differ from job listing URL)
    application_state: Optional[str] = None  # null | 'draft' | 'submitted' | 'failed'
    application_submitted_at: Optional[datetime] = None  # When successfully submitted
    application_draft: Optional[Dict[str, Any]] = None  # Saved fill values and form structure
    application_error: Optional[str] = None  # Error message if failed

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


# =============================================================================
# Response Models
# =============================================================================


class JobTrackingResponse(BaseModel):
    """Response model for job tracking operations."""
    user_id: str
    job_id: str
    status: str
    applied_at: Optional[datetime] = None
    interview_date: Optional[datetime] = None
    notes: Optional[str] = None
    offer: Optional[Dict[str, Any]] = None
    # Application automation fields
    form_url: Optional[str] = None
    application_state: Optional[str] = None
    application_submitted_at: Optional[datetime] = None
    application_draft: Optional[Dict[str, Any]] = None
    application_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_tracking(cls, tracking: JobTracking) -> "JobTrackingResponse":
        """Create response from JobTracking entity."""
        return cls(
            user_id=tracking.user_id,
            job_id=tracking.job_id,
            status=tracking.status,
            applied_at=tracking.applied_at,
            interview_date=tracking.interview_date,
            notes=tracking.notes,
            offer=tracking.offer,
            form_url=tracking.form_url,
            application_state=tracking.application_state,
            application_submitted_at=tracking.application_submitted_at,
            application_draft=tracking.application_draft,
            application_error=tracking.application_error,
            created_at=tracking.created_at,
            updated_at=tracking.updated_at,
        )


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
    def from_activity(cls, activity: JobActivity) -> "JobActivityResponse":
        """Create response from JobActivity entity."""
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


class TrackedJobsResponse(BaseModel):
    """Response for paginated tracked jobs list with counts."""
    jobs: List[Dict[str, Any]]
    total_count: int
    status_counts: Dict[str, int]


class JobTrackingDetails(BaseModel):
    """Nested tracking details for FullTrackedJob."""
    status: str
    applied_at: Optional[str] = None
    interview_date: Optional[str] = None
    notes: Optional[str] = None
    offer_details: Optional[Dict[str, Any]] = None
    # Application automation fields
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


class FullTrackedJob(BaseModel):
    """Full tracked job response with job details, tracking, company, and activities."""
    # Job fields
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
    # Related data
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
        """Create response from job, tracking, company, and activities."""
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


# =============================================================================
# Job Extraction Models (LLM extraction schema)
# =============================================================================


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
    """
    Structured extraction result from a job listing.

    Core fields are explicitly defined for consistent matching.
    Additional data captures everything else the LLM finds relevant.
    """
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
        description=(
            "Additional structured data extracted from the listing. "
            "May include: employment_type, department, equity, benefits, "
            "visa_sponsorship, remote_policy, reports_to, team_size, etc."
        )
    )
