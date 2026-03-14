"""
API Request Models

All request models for REST API endpoints, consolidated from route files.
Routes become pure routing logic with no model definitions.
"""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr

__all__ = [
    # Auth
    "LoginRequest",
    "LoginResponse",
    "RegisterRequest",
    "ChangePasswordRequest",
    "ForgotPasswordRequest",
    "ResetPasswordRequest",
    # Jobs
    "TrackJobRequest",
    "UpdateJobStatusRequest",
    "UpdateJobNotesRequest",
    "ScheduleJobInterviewRequest",
    "CompleteJobInterviewRequest",
    "RecordOfferRequest",
    "AcceptOfferRequest",
    "DeclineOfferRequest",
    "AddJobActivityRequest",
    # Contacts
    "TrackContactRequest",
    "UpdateContactTrackingRequest",
    "UpdateContactNotesRequest",
    "SetTemperatureRequest",
    "EnrollContactRequest",
    "AdvanceStepRequest",
    "CreateDraftRequest",
    "SendEmailRequest",
    "MarkRespondedRequest",
    "LogContactActivityRequest",
    # Companies
    "TrackCompanyRequest",
    "UpdateInterestRequest",
    "UpdateCompanyNotesRequest",
    # Interviews
    "ScheduleInterviewRequest",
    "CompleteInterviewRequest",
    "CancelInterviewRequest",
    "UpdateInterviewRequest",
    "UpdateInterviewNotesRequest",
    # Outreach
    "CreateTemplateRequest",
    "UpdateTemplateRequest",
    "PreviewTemplateRequest",
    "PreviewContentRequest",
    "ValidatePlaceholdersRequest",
    "UpdateDraftRequest",
    "SetSequenceTemplateRequest",
    # Sequences
    "SequenceStep",
    "CreateSequenceRequest",
    "UpdateSequenceRequest",
]


class LoginRequest(BaseModel):
    """Login request model (email-only)"""
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Login response model"""
    status: Literal["success", "failed"]
    token: Optional[str] = None
    user_id: Optional[str] = None
    email: Optional[str] = None
    message: Optional[str] = None
    must_change_password: Optional[bool] = None


class RegisterRequest(BaseModel):
    """Register request model (email-only, no username)"""
    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    """Change password request model"""
    current_password: str
    new_password: str


class ForgotPasswordRequest(BaseModel):
    """Forgot password request model"""
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password request model"""
    token: str
    new_password: str


class TrackJobRequest(BaseModel):
    """Track job request"""
    job_id: str
    notes: Optional[str] = None


class UpdateJobStatusRequest(BaseModel):
    """Update job status request"""
    status: str


class UpdateJobNotesRequest(BaseModel):
    """Update job notes request"""
    notes: str


class ScheduleJobInterviewRequest(BaseModel):
    """Schedule interview for a job request"""
    interview_date: datetime
    interview_type: Optional[str] = None
    interviewer: Optional[str] = None


class CompleteJobInterviewRequest(BaseModel):
    """Complete interview request (job context)"""
    outcome: str
    notes: Optional[str] = None


class RecordOfferRequest(BaseModel):
    """Record offer request"""
    salary: Optional[int] = None
    equity: Optional[str] = None
    bonus: Optional[int] = None
    deadline: Optional[datetime] = None


class AcceptOfferRequest(BaseModel):
    """Accept offer request"""
    start_date: Optional[datetime] = None


class DeclineOfferRequest(BaseModel):
    """Decline offer request"""
    reason: Optional[str] = None


class AddJobActivityRequest(BaseModel):
    """Add custom activity request"""
    activity_type: str
    title: str
    notes: Optional[str] = None
    contact_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class TrackContactRequest(BaseModel):
    """Track contact request"""
    contact_id: str
    notes: Optional[str] = None


class UpdateContactTrackingRequest(BaseModel):
    """Update contact tracking request"""
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    is_starred: Optional[bool] = None
    how_we_met: Optional[str] = None
    can_refer_me: Optional[bool] = None


class UpdateContactNotesRequest(BaseModel):
    """Update contact notes request"""
    notes: str


class SetTemperatureRequest(BaseModel):
    """Set temperature request"""
    temperature: str


class EnrollContactRequest(BaseModel):
    """Enroll contact in sequence request."""
    sequence_id: str


class AdvanceStepRequest(BaseModel):
    """Advance to next sequence step request."""
    next_step: int


class CreateDraftRequest(BaseModel):
    """Create draft email request."""
    subject: str
    body: str
    template_id: Optional[str] = None


class SendEmailRequest(BaseModel):
    """Send email request."""
    subject: Optional[str] = None
    body: Optional[str] = None
    template_id: Optional[str] = None
    attach_resume: bool = False
    links: Optional[List[Dict[str, str]]] = None
    external_thread_id: Optional[str] = None


class MarkRespondedRequest(BaseModel):
    """Mark as responded request"""
    temperature: str = "warm"


class LogContactActivityRequest(BaseModel):
    """Log custom activity request"""
    activity_type: str
    title: str
    notes: Optional[str] = None
    message_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class TrackCompanyRequest(BaseModel):
    """Track company request"""
    company_id: str
    interest_level: str = "interested"
    notes: Optional[str] = None


class UpdateInterestRequest(BaseModel):
    """Update interest level request"""
    interest_level: str


class UpdateCompanyNotesRequest(BaseModel):
    """Update notes request"""
    notes: str


class ScheduleInterviewRequest(BaseModel):
    """Schedule interview request"""
    company_id: str
    scheduled_at: datetime
    interview_type: str
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    duration_minutes: int = 60
    location: Optional[str] = None
    round_number: int = 1
    prep_notes: Optional[str] = None


class CompleteInterviewRequest(BaseModel):
    """Complete interview request"""
    outcome: str
    outcome_notes: Optional[str] = None
    notes: Optional[str] = None


class CancelInterviewRequest(BaseModel):
    """Cancel interview request"""
    reason: Optional[str] = None


class UpdateInterviewRequest(BaseModel):
    """Update interview request"""
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    location: Optional[str] = None
    prep_notes: Optional[str] = None
    notes: Optional[str] = None


class UpdateInterviewNotesRequest(BaseModel):
    """Update interview notes request"""
    prep_notes: Optional[str] = None
    notes: Optional[str] = None


class CreateTemplateRequest(BaseModel):
    """Create template request"""
    name: str
    body: str
    subject: Optional[str] = None
    channel: str = "email"
    category: Optional[str] = None
    attach_resume: bool = False


class UpdateTemplateRequest(BaseModel):
    """Update template request"""
    name: Optional[str] = None
    body: Optional[str] = None
    subject: Optional[str] = None
    channel: Optional[str] = None
    category: Optional[str] = None
    attach_resume: Optional[bool] = None


class PreviewTemplateRequest(BaseModel):
    """Preview template with real data"""
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


class PreviewContentRequest(BaseModel):
    """Preview template content (without saving)"""
    subject_template: str
    body_template: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


class ValidatePlaceholdersRequest(BaseModel):
    """Validate placeholders in template content"""
    subject_template: str = ""
    body_template: str


class UpdateDraftRequest(BaseModel):
    """Update draft content"""
    subject: Optional[str] = None
    body: Optional[str] = None


class SetSequenceTemplateRequest(BaseModel):
    """Set sequence template preference for a step"""
    template_id: str


class SequenceStep(BaseModel):
    """Sequence step configuration"""
    step_number: int
    delay_days: int
    template_id: Optional[str] = None
    description: Optional[str] = None


class CreateSequenceRequest(BaseModel):
    """Create sequence request"""
    name: str = "Outreach Sequence"
    steps: List[SequenceStep]
    status: str = "draft"


class UpdateSequenceRequest(BaseModel):
    """Update sequence request"""
    name: Optional[str] = None
    steps: Optional[List[SequenceStep]] = None
    status: Optional[str] = None
