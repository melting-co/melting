"""API routes for contacts"""
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.contacts.contact_manager import contact_manager
from melting.core.contacts.contact_tracking_manager import contact_tracking_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


# ============================================
# CONTACT TRACKING ENDPOINTS
# ============================================

class TrackContactRequest(BaseModel):
    status: Optional[str] = "researching"
    notes: Optional[str] = None
    last_contact_date: Optional[datetime] = None
    next_followup_date: Optional[datetime] = None


class UpdateContactTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    last_contact_date: Optional[datetime] = None
    next_followup_date: Optional[datetime] = None


@handle_exceptions()
@router.post("/{contact_id}/track")
async def track_contact(
    contact_id: str,
    request: TrackContactRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a contact for the current user"""
    tracking = await contact_tracking_manager.track_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
        **request.model_dump()
    )

    return {
        "status": "success",
        "message": "Contact tracked successfully",
        "data": tracking
    }


@handle_exceptions()
@router.delete("/{contact_id}/track")
async def untrack_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a contact"""
    await contact_tracking_manager.untrack_contact(
        user_id=current_user.user_id,
        contact_id=contact_id
    )

    return {
        "status": "success",
        "message": "Contact untracked successfully"
    }


@handle_exceptions()
@router.put("/{contact_id}/track")
async def update_contact_tracking(
    contact_id: str,
    request: UpdateContactTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update contact tracking status or metadata"""
    # Filter out None values
    updates = {k: v for k, v in request.model_dump().items() if v is not None}
    tracking = await contact_tracking_manager.update_contact_tracking(
        user_id=current_user.user_id,
        contact_id=contact_id,
        **updates
    )

    return {
        "status": "success",
        "message": "Contact tracking updated successfully",
        "data": tracking
    }


@handle_exceptions()
@router.get("/tracked/list")
async def get_tracked_contacts(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all contacts user is tracking"""
    contacts = await contact_tracking_manager.get_tracked_contacts(
        user_id=current_user.user_id,
        status=status
    )

    return {
        "status": "success",
        "data": contacts
    }


# ============================================
# APOLLO.IO INTEGRATION ENDPOINTS
# ============================================

class EnrichContactFromApolloRequest(BaseModel):
    reveal_personal_emails: bool = False
    reveal_phone_number: bool = False


@handle_exceptions()
@router.post("/{contact_id}/enrich-apollo")
async def enrich_contact_from_apollo(
    contact_id: str,
    request: EnrichContactFromApolloRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Enrich existing contact with Apollo data (uses 1 credit).

    Args:
        contact_id: Contact ID to enrich
        reveal_personal_emails: Include personal email addresses
        reveal_phone_number: Include phone numbers

    Returns:
        {
            "status": "success",
            "message": "Contact enriched with Apollo data",
            "data": {...enriched contact...}
        }

    Raises:
        ValidationException: If contact not found or insufficient credits
        SystemOperationException: If Apollo API fails
    """
    contact = await contact_manager.enrich_contact_from_apollo(
        contact_id=contact_id,
        user_id=current_user.user_id,
        **request.model_dump()
    )

    return {
        "status": "success",
        "message": "Contact enriched with Apollo data",
        "data": contact
    }
