"""
Contact Tracking API Routes - V2

User's relationships with contacts: tracking, temperature, enrollment, messaging.

V2 Design Notes:
- Temperature (relationship warmth): cold, warm, hot
- Enrollment Status (sequence state): draft_pending, awaiting_response, paused, or NULL
- Temperature and enrollment are independent

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.contact_tracking_manager import contact_tracking_manager
from melting.core.outreach.outreach_manager import outreach_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class TrackContactRequest(BaseModel):
    """Track contact request"""

    contact_id: str
    notes: Optional[str] = None


class UpdateTrackingRequest(BaseModel):
    """Update contact tracking request"""

    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    is_starred: Optional[bool] = None
    how_we_met: Optional[str] = None
    can_refer_me: Optional[bool] = None


class UpdateNotesRequest(BaseModel):
    """Update contact notes request"""

    notes: str


class SetTemperatureRequest(BaseModel):
    """Set temperature request"""

    temperature: str  # cold, warm, hot


class EnrollContactRequest(BaseModel):
    """Enroll contact in sequence request.

    Draft is auto-generated from the sequence's step 1 template.
    """

    sequence_id: str


class AdvanceStepRequest(BaseModel):
    """Advance to next sequence step request.

    Draft is auto-generated from the sequence step's template.
    """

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
    links: Optional[List[Dict[str, str]]] = None  # [{"url": "...", "label": "..."}]
    external_thread_id: Optional[str] = None  # To continue existing conversation


class MarkRespondedRequest(BaseModel):
    """Mark as responded request"""

    temperature: str = "warm"  # typically warm or hot


class LogActivityRequest(BaseModel):
    """Log custom activity request"""

    activity_type: str
    title: str
    notes: Optional[str] = None
    message_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


# =============================================================================
# CONTACT TRACKING CRUD
# =============================================================================


@router.post("")
@handle_exceptions
async def track_contact(
    request: TrackContactRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Track a contact for outreach."""
    tracking = await contact_tracking_manager.track_contact(
        user_id=current_user.user_id,
        contact_id=request.contact_id,
        notes=request.notes,
    )

    return {
        "status": "success",
        "message": "Contact tracked",
        "data": tracking,
    }


@router.delete("/{contact_id}")
@handle_exceptions
async def untrack_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Stop tracking a contact."""
    removed = await contact_tracking_manager.untrack_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "message": "Contact untracked" if removed else "Contact was not tracked",
    }


@router.get("")
@handle_exceptions
async def get_tracked_contacts(
    company_id: Optional[str] = None,
    temperature: Optional[str] = None,
    is_enrolled: Optional[bool] = None,
    is_starred: Optional[bool] = None,
    limit: int = Query(100, ge=1, le=500),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List user's tracked contacts with optional filters."""
    result = await contact_tracking_manager.get_tracked_contacts(
        user_id=current_user.user_id,
        company_id=company_id,
        temperature=temperature,
        is_enrolled=is_enrolled,
        is_starred=is_starred,
        limit=limit,
    )

    return {
        "status": "success",
        "data": result.model_dump(),
    }


@router.get("/drafts")
@handle_exceptions
async def get_pending_drafts(
    company_id: Optional[str] = Query(None),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get contacts with pending drafts for approval."""
    drafts = await outreach_manager.get_pending_drafts(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": drafts,
    }


@router.get("/activities")
@handle_exceptions
async def get_recent_activities(
    limit: int = Query(20, ge=1, le=100),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get recent activities across all tracked contacts."""
    activities = await contact_tracking_manager.get_recent_activities(
        user_id=current_user.user_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": activities,
    }


@router.post("/scan-inbox")
@handle_exceptions
async def scan_inbox(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Scan Gmail inbox for responses from tracked contacts."""
    result = await outreach_manager.process_inbox_responses(
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "message": f"Found {result.responses_detected} responses",
        "data": result,
    }


@router.get("/{contact_id}")
@handle_exceptions
async def get_tracked_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get tracking record for a specific contact."""
    tracking = await contact_tracking_manager.get_tracked_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "data": tracking,
    }


@router.patch("/{contact_id}")
@handle_exceptions
async def update_tracking(
    contact_id: str,
    request: UpdateTrackingRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update contact tracking fields (notes, tags, starred, etc.)."""
    tracking = await contact_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        contact_id=contact_id,
        notes=request.notes,
        tags=request.tags,
        is_starred=request.is_starred,
        how_we_met=request.how_we_met,
        can_refer_me=request.can_refer_me,
    )

    return {
        "status": "success",
        "data": tracking,
    }


@router.patch("/{contact_id}/notes")
@handle_exceptions
async def update_notes(
    contact_id: str,
    request: UpdateNotesRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update notes about a tracked contact."""
    tracking = await contact_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        contact_id=contact_id,
        notes=request.notes,
    )

    return {
        "status": "success",
        "data": tracking,
    }


# =============================================================================
# TEMPERATURE
# =============================================================================


@router.post("/{contact_id}/temperature")
@handle_exceptions
async def set_temperature(
    contact_id: str,
    request: SetTemperatureRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Set contact relationship temperature (cold/warm/hot)."""
    tracking = await contact_tracking_manager.set_temperature(
        user_id=current_user.user_id,
        contact_id=contact_id,
        temperature=request.temperature,
    )

    return {
        "status": "success",
        "data": tracking,
    }


# =============================================================================
# ENROLLMENT
# =============================================================================


@router.post("/{contact_id}/enroll")
@handle_exceptions
async def enroll_contact(
    contact_id: str,
    request: EnrollContactRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Enroll contact in a sequence (auto-creates draft from template)."""
    tracking = await outreach_manager.enroll_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
        sequence_id=request.sequence_id,
    )

    return {
        "status": "success",
        "message": "Contact enrolled in sequence",
        "data": tracking,
    }


@router.post("/{contact_id}/unenroll")
@handle_exceptions
async def unenroll_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Remove contact from sequence (deletes pending draft)."""
    tracking = await outreach_manager.unenroll_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "message": "Contact unenrolled from sequence",
        "data": tracking,
    }


@router.post("/{contact_id}/pause")
@handle_exceptions
async def pause_enrollment(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Pause contact's sequence enrollment."""
    tracking = await outreach_manager.pause_enrollment(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "message": "Sequence paused",
        "data": tracking,
    }


@router.post("/{contact_id}/resume")
@handle_exceptions
async def resume_enrollment(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Resume contact's paused sequence enrollment."""
    tracking = await outreach_manager.resume_enrollment(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "message": "Sequence resumed",
        "data": tracking,
    }


@router.post("/{contact_id}/advance")
@handle_exceptions
async def advance_step(
    contact_id: str,
    request: AdvanceStepRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Advance contact to next sequence step (auto-creates draft from template)."""
    tracking = await outreach_manager.advance_step(
        user_id=current_user.user_id,
        contact_id=contact_id,
        next_step=request.next_step,
    )

    return {
        "status": "success",
        "message": f"Advanced to step {request.next_step}",
        "data": tracking,
    }


# =============================================================================
# ONE-OFF MESSAGING
# =============================================================================


@router.get("/{contact_id}/threads")
@handle_exceptions
async def get_contact_threads(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get conversation threads and pending draft for a contact."""
    draft = await outreach_manager.get_contact_draft(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "data": {"messages": [], "draft": draft},
    }


@router.post("/{contact_id}/draft")
@handle_exceptions
async def create_draft(
    contact_id: str,
    request: CreateDraftRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a draft email for a contact."""
    draft = await outreach_manager.save_draft(
        user_id=current_user.user_id,
        contact_id=contact_id,
        subject=request.subject,
        body=request.body,
        template_id=request.template_id,
    )

    return {
        "status": "success",
        "message": "Draft created",
        "data": draft,
    }


@router.post("/{contact_id}/send")
@handle_exceptions
async def send_email(
    contact_id: str,
    request: SendEmailRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Send an email to a contact.

    Automatically detects sequence enrollment and advances steps if applicable.
    Pass external_thread_id to continue an existing conversation thread.
    """
    message = await outreach_manager.send_message(
        user_id=current_user.user_id,
        contact_id=contact_id,
        subject=request.subject,
        body=request.body,
        template_id=request.template_id,
        attach_resume=request.attach_resume,
        links=request.links,
        external_thread_id=request.external_thread_id,
    )

    return {
        "status": "success",
        "message": "Email sent",
        "data": message,
    }


# =============================================================================
# RESPONSE HANDLING
# =============================================================================


@router.post("/{contact_id}/responded")
@handle_exceptions
async def mark_responded(
    contact_id: str,
    request: MarkRespondedRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Mark contact as having responded (sets temperature, clears enrollment)."""
    tracking = await contact_tracking_manager.mark_responded(
        user_id=current_user.user_id,
        contact_id=contact_id,
        temperature=request.temperature,
    )

    return {
        "status": "success",
        "message": "Contact marked as responded",
        "data": tracking,
    }


# =============================================================================
# TIMELINE & ACTIVITIES
# =============================================================================


@router.get("/{contact_id}/timeline")
@handle_exceptions
async def get_timeline(
    contact_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get activity timeline for a contact."""
    activities = await contact_tracking_manager.get_timeline(
        user_id=current_user.user_id,
        contact_id=contact_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": activities,
    }


@router.post("/{contact_id}/activity")
@handle_exceptions
async def log_activity(
    contact_id: str,
    request: LogActivityRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Log a custom activity for a contact."""
    activity = await contact_tracking_manager.log_activity(
        user_id=current_user.user_id,
        contact_id=contact_id,
        activity_type=request.activity_type,
        title=request.title,
        notes=request.notes,
        message_id=request.message_id,
        metadata=request.metadata,
    )

    return {
        "status": "success",
        "message": "Activity logged",
        "data": activity,
    }
