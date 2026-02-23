"""
User Domain Models

Database entity model for users and response models.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict

# =============================================================================
# Profile Validation Constants
# =============================================================================

# Enum fields (single value)
VALID_SENIORITY_LEVELS = {"junior", "mid", "senior", "staff", "principal", "director", "vp", "c-level"}
VALID_REMOTE_PREFERENCES = {"remote", "hybrid", "onsite", "flexible"}
VALID_TONES = {"professional", "casual", "friendly"}

# List of enum fields
VALID_COMPANY_STAGES = {"pre-seed", "seed", "series_a", "series_b", "series_c", "growth", "public"}
VALID_COMPANY_SIZES = {"1-10", "11-50", "51-200", "201-1000", "1000+"}

VALID_GENDERS = {"male", "female", "non_binary", "prefer_not_to_say", "other"}
VALID_RACE_ETHNICITIES = {
    "hispanic_latino", "white", "black_african_american", "asian",
    "native_american", "pacific_islander", "two_or_more", "prefer_not_to_say",
}
VALID_VETERAN_STATUSES = {"veteran", "not_veteran", "prefer_not_to_say"}
VALID_DISABILITY_STATUSES = {"yes", "no", "prefer_not_to_say"}
VALID_WORK_AUTHORIZATIONS = {"us_citizen", "permanent_resident", "require_sponsorship", "have_visa", "other"}


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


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
    gmail: Optional[Dict[str, Any]] = Field(default=None, exclude=True)  # Contains OAuth credentials

    @field_validator('resume', 'profile', 'gmail', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Invite flow
    temp_password_expires_at: Optional[datetime] = None

    # Password reset
    password_reset_token_hash: Optional[str] = Field(default=None, exclude=True)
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
# Response Models
# =============================================================================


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
