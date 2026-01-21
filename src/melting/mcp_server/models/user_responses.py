"""
MCP Response Models for User Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields like user_id and metadata.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.models.contacts import ContactActivityResponse
from melting.core.models.users import ProfileStatus


def format_datetime(dt: Any) -> Optional[str]:
    """Format datetime as YYYY-MM-DD HH:MM date string."""
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt[:16] if len(dt) > 16 else dt  # YYYY-MM-DDTHH:MM
    if isinstance(dt, datetime):
        return dt.strftime("%Y-%m-%d %H:%M")
    return str(dt)


class UserProfile(BaseModel):
    """
    User profile summary.

    Used by: get_user_profile
    """

    name: str
    gmail_email: Optional[str] = None
    has_resume: bool
    resume_filename: Optional[str] = None
    profile: Optional[Dict[str, Any]] = None

    @classmethod
    def from_context(
        cls,
        first_name: Optional[str],
        last_name: Optional[str],
        gmail_email: Optional[str],
        has_resume: bool,
        resume_filename: Optional[str],
        profile: Optional[Dict[str, Any]],
    ) -> "UserProfile":
        """Create from user context data."""
        first = first_name or ""
        last = last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            name=name,
            gmail_email=gmail_email,
            has_resume=has_resume,
            resume_filename=resume_filename,
            profile=profile,
        )


class ProfileStatusResult(BaseModel):
    """
    Profile completeness status.

    Used by: get_profile_status
    """

    profile_complete: bool
    missing_fields: List[str]

    @classmethod
    def from_domain(cls, status: ProfileStatus) -> "ProfileStatusResult":
        """Create from ProfileStatus domain model."""
        return cls(
            profile_complete=status.profile_complete,
            missing_fields=status.missing_fields,
        )


class PipelineStats(BaseModel):
    """
    Job pipeline statistics.

    Used by: get_job_pipeline_stats
    """

    total: int
    saved: int
    applied: int
    interviewing: int
    offer: int
    rejected: int
    withdrawn: int

    @classmethod
    def from_counts(cls, counts: Dict[str, int]) -> "PipelineStats":
        """Create from status counts dict.

        Note: DAO uses GROUP BY status, so keys only exist for statuses with jobs.
        Using .get(status, 0) is correct - missing key means zero jobs in that status.
        """
        return cls(
            total=sum(counts.values()),
            saved=counts.get("saved", 0),  # noqa: ignore principle linter
            applied=counts.get("applied", 0),  # noqa: ignore principle linter
            interviewing=counts.get("interviewing", 0),  # noqa: ignore principle linter
            offer=counts.get("offer", 0),  # noqa: ignore principle linter
            rejected=counts.get("rejected", 0),  # noqa: ignore principle linter
            withdrawn=counts.get("withdrawn", 0),  # noqa: ignore principle linter
        )


class JobActivitySummary(BaseModel):
    """
    Slim job activity for activity feeds.

    Used by: get_recent_job_activities
    """

    job_id: str
    job_title: str
    company: str
    activity_type: str
    title: str
    occurred_at: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JobActivitySummary":
        """Create from job activity dict (DAO result)."""
        return cls(
            job_id=str(data["job_id"]),
            job_title=data["job_title"],
            company=data["company_name"],
            activity_type=data["activity_type"],
            title=data["title"],
            occurred_at=format_datetime(data.get("occurred_at")),  # noqa: ignore principle linter
        )


class ContactActivitySummary(BaseModel):
    """
    Slim contact activity for activity feeds.

    Used by: get_recent_contact_activities
    """

    contact_id: str
    activity_type: str
    title: str
    occurred_at: Optional[str] = None

    @classmethod
    def from_response(cls, activity: ContactActivityResponse) -> "ContactActivitySummary":
        """Create from ContactActivityResponse."""
        return cls(
            contact_id=activity.contact_id,
            activity_type=activity.activity_type,
            title=activity.title,
            occurred_at=format_datetime(activity.occurred_at),
        )
