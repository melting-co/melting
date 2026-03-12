"""
Company Tracking API Routes - V2

User's relationship with companies: tracking, interest levels, pursuit status.

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.company_tracking_manager import company_tracking_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class TrackCompanyRequest(BaseModel):
    """Track company request"""

    company_id: str
    interest_level: str = "interested"  # interested, priority, paused, not_interested
    notes: Optional[str] = None


class UpdateInterestRequest(BaseModel):
    """Update interest level request"""

    interest_level: str


class UpdateNotesRequest(BaseModel):
    """Update notes request"""

    notes: str


# =============================================================================
# TRACKING CRUD
# =============================================================================


@router.post("")
@handle_exceptions
async def track_company(
    request: TrackCompanyRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Add company to user's tracking list."""
    tracking = await company_tracking_manager.track_company(
        user_id=current_user.user_id,
        company_id=request.company_id,
        interest_level=request.interest_level,
        notes=request.notes,
    )

    return {
        "status": "success",
        "message": "Company tracked",
        "data": tracking,
    }


@router.delete("/{company_id}")
@handle_exceptions
async def untrack_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Remove company from user's tracking list."""
    removed = await company_tracking_manager.untrack_company(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "message": "Company untracked" if removed else "Company was not tracked",
    }


@router.get("")
@handle_exceptions
async def get_tracked_companies(
    interest_level: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List user's tracked companies with optional interest filter."""
    result = await company_tracking_manager.get_tracked_companies(
        user_id=current_user.user_id,
        interest_level=interest_level,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": result.model_dump(),
    }


@router.get("/with-stats")
@handle_exceptions
async def get_tracked_companies_with_stats(
    interest_level: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    List user's tracked companies with activity stats.

    Returns companies with inline stats:
    - jobs_count: Total tracked jobs at company
    - jobs_active: Jobs in applied/interviewing/offer states
    - contacts_count: Total tracked contacts at company
    - contacts_enrolled: Contacts enrolled in sequences
    - drafts_pending: Draft messages for contacts at company
    - activity_score: Computed score 1-5 (higher = more activity)

    Companies are sorted by activity_score DESC, then updated_at DESC.
    """
    companies = await company_tracking_manager.get_tracked_companies_with_stats(
        user_id=current_user.user_id,
        interest_level=interest_level,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": companies,
    }


@router.get("/counts")
@handle_exceptions
async def get_tracking_counts(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get counts of tracked companies by interest level."""
    result = await company_tracking_manager.get_tracked_companies(
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "data": result.interest_counts,
    }


@router.get("/{company_id}")
@handle_exceptions
async def get_tracked_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get tracking record for a specific company."""
    tracking = await company_tracking_manager.get_tracked_company(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": tracking,
    }


# =============================================================================
# INTEREST & NOTES
# =============================================================================


@router.patch("/{company_id}/interest")
@handle_exceptions
async def update_interest_level(
    company_id: str,
    request: UpdateInterestRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Change interest level (interested, priority, paused, not_interested)."""
    tracking = await company_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        company_id=company_id,
        interest_level=request.interest_level,
    )

    return {
        "status": "success",
        "data": tracking,
    }


@router.patch("/{company_id}/notes")
@handle_exceptions
async def update_notes(
    company_id: str,
    request: UpdateNotesRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update notes about a tracked company."""
    tracking = await company_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        company_id=company_id,
        notes=request.notes,
    )

    return {
        "status": "success",
        "data": tracking,
    }


# =============================================================================
# PURSUIT STATUS & TIMELINE
# =============================================================================


@router.get("/{company_id}/pursuit")
@handle_exceptions
async def get_pursuit_status(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get aggregated pursuit status at a company.

    Includes job counts by status and contact counts by temperature.
    """
    status = await company_tracking_manager.get_pursuit_status(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": status,
    }


@router.get("/{company_id}/timeline")
@handle_exceptions
async def get_company_timeline(
    company_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get unified activity timeline at a company.

    Merges job and contact activities, sorted by date.
    """
    timeline = await company_tracking_manager.get_timeline(
        user_id=current_user.user_id,
        company_id=company_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": timeline,
    }
