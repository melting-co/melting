"""
MCP Response Models for Job Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields, pipeline statuses, and third-party IDs.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.models.jobs import (
    FullTrackedJob,
    Job,
    JobTrackingResponse,
)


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
        # Already a string - extract just the date part (YYYY-MM-DD)
        return dt[:10]
    return dt.strftime("%Y-%m-%d")


class JobSummary(BaseModel):
    """
    Slim job for list views.

    Used by: get_tracked_jobs, get_company_jobs
    """

    job_id: str
    title: str
    company: str
    company_id: str
    location: Optional[str] = None
    remote_policy: Optional[str] = None
    seniority: Optional[str] = None
    salary_range: Optional[str] = None
    application_url: str  # URL to the job posting
    discovered_at: Optional[str] = None  # YYYY-MM-DD, when job was discovered
    status: Optional[str] = None  # Only set if tracked
    applied_at: Optional[str] = None  # YYYY-MM-DD, only set if tracked

    @classmethod
    def from_tracked_dict(cls, data: Dict[str, Any]) -> "JobSummary":
        """Create from tracked job dict (get_tracked_jobs result)."""
        salary_range = format_salary_range(
            data.get("salary_min"),
            data.get("salary_max"),
        )

        applied_at = None
        if data.get("applied_at"):
            applied_at = format_date(data["applied_at"])

        discovered_at = None
        if data.get("discovered_at"):
            discovered_at = format_date(data["discovered_at"])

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
        """Create from Job model (get_company_jobs result)."""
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
            status=None,  # Not tracked
            applied_at=None,
        )


class JobDetail(BaseModel):
    """
    Full job details for single-job views.

    Used by: get_job
    """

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

    # Enrichment data (extracted from enrichment JSONB)
    description: Optional[str] = None
    requirements: List[str] = []

    # Tracking (only set if tracked)
    status: Optional[str] = None
    applied_at: Optional[str] = None  # YYYY-MM-DD
    interview_date: Optional[str] = None  # YYYY-MM-DD
    notes: Optional[str] = None
    offer: Optional[Dict[str, Any]] = None

    @classmethod
    def from_full_tracked_job(cls, job: FullTrackedJob) -> "JobDetail":
        """Create from FullTrackedJob (get_job result)."""
        # Format salary range
        salary_range = format_salary_range(
            job.salary_min,
            job.salary_max,
            job.salary_currency or "USD",
        )

        # Extract description and requirements from enrichment
        # Note: enrichment is JSONB that may not have all keys depending on source
        description = None
        requirements: List[str] = []
        if job.enrichment:
            description = job.enrichment.get("description")
            requirements = job.enrichment.get("requirements", [])  # noqa: ignore principle linter

        # Tracking dates are already ISO strings from FullTrackedJob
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
    """
    Result of track/update operations.

    Used by: update_job
    """

    job_id: str
    status: str
    message: str

    @classmethod
    def from_tracking_response(
        cls,
        tracking: JobTrackingResponse,
        message: str,
    ) -> "JobTrackingResult":
        """Create from JobTrackingResponse."""
        return cls(
            job_id=tracking.job_id,
            status=tracking.status,
            message=message,
        )


# =============================================================================
# List/Collection Result Models (for LLM output schema visibility)
# =============================================================================


class JobListResult(BaseModel):
    """Result of listing tracked jobs."""

    jobs: List[JobSummary]
    count: int


class CompanyJobsResult(BaseModel):
    """Result of listing jobs at a company."""

    jobs: List[JobSummary]
    count: int
    last_discovered_at: Optional[str] = None


# =============================================================================
# Action Result Models
# =============================================================================


class UntrackResult(BaseModel):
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


class DiscoveryStatusResult(BaseModel):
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
