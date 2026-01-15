"""
Admin Domain Models

Models for admin operations including:
- Application entity (user onboarding applications)
"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Entity Models (Database)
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


# =============================================================================
# Response Models
# =============================================================================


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
    def from_application(cls, application: Application) -> "ApplicationResponse":
        """Create response from Application entity."""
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
