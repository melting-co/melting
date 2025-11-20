"""API routes for contacts"""
from fastapi import APIRouter, Query, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from melting.core.contacts.contact_manager import contact_manager
from melting.core.response_handler import handle_exceptions
from melting.core.auth.user_context import get_current_user
from melting.core.auth.request_context import RequestContext

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


class CreateContactRequest(BaseModel):
    first_name: str
    last_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    company_id: Optional[str] = None
    linkedin_url: Optional[str] = None
    source: Optional[str] = None
    source_metadata: Optional[Dict[str, Any]] = None
    location: Optional[str] = None
    bio: Optional[str] = None
    notes: Optional[str] = None


class UpdateContactRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    company_id: Optional[str] = None
    linkedin_url: Optional[str] = None
    source: Optional[str] = None
    source_metadata: Optional[Dict[str, Any]] = None
    location: Optional[str] = None
    bio: Optional[str] = None
    notes: Optional[str] = None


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


class ScheduleFollowupRequest(BaseModel):
    followup_date: datetime
    notes: Optional[str] = None


# ============================================
# CONTACT CRUD ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("")
async def create_contact(request: CreateContactRequest) -> Dict[str, Any]:
    """Create new contact"""
    contact = await contact_manager.create_contact(**request.model_dump())

    return {
        "status": "success",
        "message": "Contact created successfully",
        "data": contact
    }


@handle_exceptions()
@router.get("/{contact_id}")
async def get_contact(contact_id: str) -> Dict[str, Any]:
    """Get contact by ID"""
    contact = await contact_manager.get_contact(contact_id)

    return {
        "status": "success",
        "data": contact
    }


@handle_exceptions()
@router.put("/{contact_id}")
async def update_contact(contact_id: str, request: UpdateContactRequest) -> Dict[str, Any]:
    """Update contact"""
    # Filter out None values
    updates = {k: v for k, v in request.model_dump().items() if v is not None}
    contact = await contact_manager.update_contact(contact_id, **updates)

    return {
        "status": "success",
        "message": "Contact updated successfully",
        "data": contact
    }


@handle_exceptions()
@router.delete("/{contact_id}")
async def delete_contact(contact_id: str) -> Dict[str, Any]:
    """Delete contact"""
    await contact_manager.delete_contact(contact_id)

    return {
        "status": "success",
        "message": "Contact deleted successfully"
    }


@handle_exceptions()
@router.get("/search/query")
async def search_contacts(
    name: Optional[str] = None,
    company_id: Optional[str] = None,
    source: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """Search contacts with filters"""
    result = await contact_manager.search_contacts(
        name=name,
        company_id=company_id,
        source=source,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.get("/company/{company_id}/list")
async def get_company_contacts(company_id: str) -> Dict[str, Any]:
    """Get all contacts at a specific company"""
    contacts = await contact_manager.get_company_contacts(company_id)

    return {
        "status": "success",
        "data": contacts
    }


# ============================================
# CONTACT TRACKING ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("/{contact_id}/track")
async def track_contact(
    contact_id: str,
    request: TrackContactRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a contact for the current user"""
    tracking = await contact_manager.track_contact(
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
    await contact_manager.untrack_contact(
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
    tracking = await contact_manager.update_contact_tracking(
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
    contacts = await contact_manager.get_tracked_contacts(
        user_id=current_user.user_id,
        status=status
    )

    return {
        "status": "success",
        "data": contacts
    }


class RecordOutreachRequest(BaseModel):
    notes: Optional[str] = None


@handle_exceptions()
@router.post("/{contact_id}/outreach")
async def record_outreach(
    contact_id: str,
    request: RecordOutreachRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Record that user sent outreach to a contact"""
    tracking = await contact_manager.record_contact_outreach(
        user_id=current_user.user_id,
        contact_id=contact_id,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Outreach recorded successfully",
        "data": tracking
    }


@handle_exceptions()
@router.post("/{contact_id}/followup")
async def schedule_followup(
    contact_id: str,
    request: ScheduleFollowupRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Schedule next followup with a contact"""
    tracking = await contact_manager.schedule_followup(
        user_id=current_user.user_id,
        contact_id=contact_id,
        followup_date=request.followup_date,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Followup scheduled successfully",
        "data": tracking
    }


@handle_exceptions()
@router.get("/followup/pending")
async def get_contacts_needing_followup(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get contacts with upcoming or overdue followup dates"""
    contacts = await contact_manager.get_contacts_needing_followup(
        user_id=current_user.user_id
    )

    return {
        "status": "success",
        "data": contacts
    }
