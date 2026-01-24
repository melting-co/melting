"""
Admin API Routes - V2

Handles admin operations:
- Application review (onboarding waitlist)
- User management
- Platform statistics

Note: Auth is handled by JWTAuthMiddleware.
Admin routes use require_admin dependency for authorization.
Application submission (POST /applications) is public - add to middleware exclusions.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr

from melting.api.response_handler import handle_exceptions
from melting.core.admin_manager import admin_manager
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class ApplicationSubmitRequest(BaseModel):
    """Public application submission request"""

    email: EmailStr
    name: str
    job_search_stage: str  # exploring, active, urgent
    urgency: str  # low, medium, high
    current_status: str  # employed, unemployed, student
    linkedin_url: Optional[str] = None
    referral_source: Optional[str] = None
    additional_info: Optional[str] = None


class ApplicationUpdateRequest(BaseModel):
    """Admin application update request"""

    status: Optional[str] = None
    admin_notes: Optional[str] = None


class RejectApplicationRequest(BaseModel):
    """Reject application request"""

    reason: Optional[str] = None


class UpdateUserRequest(BaseModel):
    """Admin user update request"""

    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None


# =============================================================================
# APPLICATION ROUTES (public submission, admin management)
# =============================================================================


@router.post("/applications")
@handle_exceptions
async def submit_application(
    request: ApplicationSubmitRequest,
    http_request: Request,
) -> Dict[str, Any]:
    """
    Submit new onboarding application.

    This endpoint is PUBLIC (no auth required) - it's the onboarding form.
    Must be added to middleware public_endpoints list.
    """
    # Get IP address from request
    ip_address = http_request.client.host if http_request.client else None

    application = await admin_manager.create_application(
        email=request.email,
        name=request.name,
        job_search_stage=request.job_search_stage,
        urgency=request.urgency,
        current_status=request.current_status,
        linkedin_url=request.linkedin_url,
        referral_source=request.referral_source,
        additional_info=request.additional_info,
        ip_address=ip_address,
    )

    return {
        "status": "success",
        "message": "Application submitted successfully",
        "data": {"application_id": application.id},
    }


@router.get("/applications")
@handle_exceptions
async def list_applications(
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """List all applications (admin only)."""
    applications = await admin_manager.list_applications(
        status=status,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": applications,
    }


@router.get("/applications/{application_id}")
@handle_exceptions
async def get_application(
    application_id: str,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get application details (admin only)."""
    application = await admin_manager.get_application(application_id)

    return {
        "status": "success",
        "data": application,
    }


@router.patch("/applications/{application_id}")
@handle_exceptions
async def update_application(
    application_id: str,
    request: ApplicationUpdateRequest,
    user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Set status or admin notes on an application."""
    application = await admin_manager.update_application(
        application_id=application_id,
        admin_user_id=user.user_id,
        status=request.status,
        admin_notes=request.admin_notes,
    )

    return {
        "status": "success",
        "data": application,
    }


@router.post("/applications/{application_id}/approve")
@handle_exceptions
async def approve_application(
    application_id: str,
    user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Approve application and create user account (admin only).

    Returns temporary password for the new user.
    """
    result = await admin_manager.approve_application(
        application_id=application_id,
        admin_user_id=user.user_id,
    )

    return {
        "status": "success",
        "message": "Application approved and user account created",
        "data": result,
    }


@router.post("/applications/{application_id}/reject")
@handle_exceptions
async def reject_application(
    application_id: str,
    request: RejectApplicationRequest,
    user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Mark application as rejected with optional reason."""
    application = await admin_manager.reject_application(
        application_id=application_id,
        admin_user_id=user.user_id,
        reason=request.reason,
    )

    return {
        "status": "success",
        "message": "Application rejected",
        "data": application,
    }


# =============================================================================
# USER MANAGEMENT ROUTES (admin only)
# =============================================================================


@router.get("/users")
@handle_exceptions
async def list_users(
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """List all users (admin only)."""
    users = await admin_manager.get_all_users()

    return {
        "status": "success",
        "data": users,
    }


@router.get("/users/{user_id}")
@handle_exceptions
async def get_user(
    user_id: str,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get user details (admin only)."""
    user = await admin_manager.get_user_details(user_id)

    return {
        "status": "success",
        "data": user,
    }


@router.patch("/users/{user_id}")
@handle_exceptions
async def update_user(
    user_id: str,
    request: UpdateUserRequest,
    admin_user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Set is_active or is_admin flags on a user."""
    data = {}
    if request.is_active is not None:
        data["is_active"] = request.is_active
    if request.is_admin is not None:
        data["is_admin"] = request.is_admin

    user = await admin_manager.update_user(
        user_id=user_id,
        admin_user_id=admin_user.user_id,
        data=data,
    )

    return {
        "status": "success",
        "data": user,
    }


@router.post("/users/{user_id}/deactivate")
@handle_exceptions
async def deactivate_user(
    user_id: str,
    admin_user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Deactivate user account (admin only)."""
    user = await admin_manager.update_user(
        user_id=user_id,
        admin_user_id=admin_user.user_id,
        data={"is_active": False},
    )

    return {
        "status": "success",
        "message": "User deactivated",
        "data": user,
    }


@router.post("/users/{user_id}/reset-password")
@handle_exceptions
async def reset_user_password(
    user_id: str,
    admin_user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Generate temporary password and require change on next login."""
    result = await admin_manager.reset_user_password(
        user_id=user_id,
        admin_user_id=admin_user.user_id,
    )

    return {
        "status": "success",
        "data": result,
    }


@router.delete("/users/{user_id}")
@handle_exceptions
async def delete_user(
    user_id: str,
    admin_user: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Permanently remove user and all associated data."""
    result = await admin_manager.delete_user(
        user_id=user_id,
        admin_user_id=admin_user.user_id,
    )

    return {
        "status": "success",
        "data": result,
    }


# =============================================================================
# PLATFORM STATS ROUTES (admin only)
# =============================================================================


@router.get("/stats")
@handle_exceptions
async def get_platform_stats(
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get platform-wide statistics (admin only)."""
    stats = await admin_manager.get_platform_stats()

    return {
        "status": "success",
        "data": stats,
    }


@router.get("/usage")
@handle_exceptions
async def get_platform_usage(
    days: int = 30,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get platform usage/sourcing metrics (admin only)."""
    stats = await admin_manager.get_sourcing_stats(days=days)

    return {
        "status": "success",
        "data": stats,
    }


# =============================================================================
# SIGNALS ROUTES (admin only)
# =============================================================================


@router.post("/signals/process")
@handle_exceptions
async def process_signals(
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Process unprocessed signals by matching to existing companies.

    This endpoint triggers the signal processing pipeline:
    1. For each unprocessed signal, try to match by company_domain
    2. If no match, try to match by company_name
    3. Mark signal as processed (linked or unlinked)

    Unlinked signals can be manually linked by users via "Find company".
    """
    from melting.core.signals_manager import signals_manager

    result = await signals_manager.process_signals()

    return {
        "status": result.status,
        "processed": result.processed,
        "linked": result.linked,
        "unlinked": result.unlinked,
        "failed": result.failed,
        "errors": result.errors,
    }


@router.get("/signals/stats")
@handle_exceptions
async def get_signals_stats(
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get signal processing statistics."""
    from melting.core.signals_manager import signals_manager

    stats = await signals_manager.get_stats()

    return {
        "status": "success",
        "data": stats,
    }


# =============================================================================
# SCRAPER RUNS ROUTES (admin only)
# =============================================================================


@router.get("/scraper-runs")
@handle_exceptions
async def list_scraper_runs(
    source: Optional[str] = None,
    status: Optional[str] = None,
    days: int = 7,
    limit: int = 50,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """
    List scraper runs with optional filters.

    Args:
        source: Filter by source (techcrunch, builtin_nyc, etc.)
        status: Filter by status (running, completed, failed)
        days: Only include runs from the last N days (default 7)
        limit: Maximum number of runs to return (default 50)
    """
    from melting.core.signals_manager import signals_manager

    runs = await signals_manager.get_scraper_runs(
        source=source,
        status=status,
        days=days,
        limit=limit,
    )

    return {
        "status": "success",
        "data": runs,
    }


@router.get("/scraper-runs/stats")
@handle_exceptions
async def get_scraper_runs_stats(
    days: int = 30,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Get aggregate statistics for scraper runs.

    Args:
        days: Only include runs from the last N days (default 30)
    """
    from melting.core.signals_manager import signals_manager

    stats = await signals_manager.get_scraper_run_stats(days=days)

    return {
        "status": "success",
        "data": stats,
    }


@router.get("/scraper-runs/{run_id}")
@handle_exceptions
async def get_scraper_run(
    run_id: str,
    _: RequestContext = Depends(require_admin),
) -> Dict[str, Any]:
    """Get scraper run details by ID."""
    from melting.core.signals_manager import signals_manager

    run = await signals_manager.get_scraper_run(run_id)

    return {
        "status": "success",
        "data": run,
    }
