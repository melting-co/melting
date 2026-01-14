"""
Applications API Routes

Handles application submissions (public) and admin review operations.
"""

from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr

from melting.api.response_handler import handle_exceptions
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import require_current_user
from melting.core.onboarding_manager import onboarding_manager

router = APIRouter(prefix="/api/applications")


# ============================================
# REQUEST MODELS
# ============================================


class SubmitApplicationRequest(BaseModel):
    """Request model for submitting an application"""
    email: EmailStr
    name: str
    linkedin_url: Optional[str] = None
    # Multiple choice fields
    job_search_stage: Literal['actively_interviewing', 'casually_looking', 'starting_soon', 'just_exploring']
    urgency: Literal['asap', 'within_3_months', 'just_exploring']
    current_status: Literal['employed', 'unemployed', 'freelancing', 'student']
    # Optional text fields
    referral_source: Optional[str] = None
    additional_info: Optional[str] = None


class UpdateApplicationRequest(BaseModel):
    """Request model for updating an application (admin only)"""
    admin_notes: Optional[str] = None
    status: Optional[str] = None


class CompleteProfileRequest(BaseModel):
    """Request model for completing user profile"""
    new_password: str
    display_name: Optional[str] = None
    phone_number: Optional[str] = None
    job_title: Optional[str] = None
    company: Optional[str] = None


# ============================================
# HELPER FUNCTIONS
# ============================================


def get_client_ip(request: Request) -> Optional[str]:
    """Extract client IP from request, handling proxies"""
    # Check X-Forwarded-For header first (for proxied requests)
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # Take the first IP in the chain (original client)
        return forwarded_for.split(",")[0].strip()

    # Fall back to direct client IP
    if request.client:
        return request.client.host

    return None


# ============================================
# PUBLIC ENDPOINTS
# ============================================


@handle_exceptions()
@router.post("/submit")
async def submit_application(
    request_body: SubmitApplicationRequest,
    request: Request
) -> Dict[str, Any]:
    """
    Submit a new application (public endpoint).

    Rate limited via global middleware.
    """
    ip_address = get_client_ip(request)

    result = await onboarding_manager.submit_application(
        email=request_body.email,
        name=request_body.name,
        job_search_stage=request_body.job_search_stage,
        urgency=request_body.urgency,
        current_status=request_body.current_status,
        linkedin_url=request_body.linkedin_url,
        referral_source=request_body.referral_source,
        additional_info=request_body.additional_info,
        ip_address=ip_address
    )

    # Notify admins of new application
    await onboarding_manager.notify_admins_new_application(
        application_id=result["application_id"],
        applicant_name=request_body.name,
        applicant_email=request_body.email
    )

    return {
        "status": "success",
        "message": "Application submitted successfully",
        "data": result
    }


# ============================================
# ADMIN ENDPOINTS
# ============================================


@handle_exceptions()
@router.get("")
async def list_applications(
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    List all applications (admin only).

    Query params:
        status: Filter by status (pending, approved, waitlisted)
        limit: Max results (default 100)
        offset: Pagination offset (default 0)
    """
    result = await onboarding_manager.get_applications(
        status=status,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.get("/{application_id}")
async def get_application(
    application_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get application details (admin only)"""
    application = await onboarding_manager.get_application(application_id)

    return {
        "status": "success",
        "data": application
    }


@handle_exceptions()
@router.patch("/{application_id}")
async def update_application(
    application_id: str,
    request_body: UpdateApplicationRequest,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Update application (admin only).

    Editable fields: admin_notes, status
    """
    updated = await onboarding_manager.update_application(
        application_id=application_id,
        admin_notes=request_body.admin_notes,
        status=request_body.status,
        reviewed_by=user.user_id
    )

    return {
        "status": "success",
        "message": "Application updated",
        "data": updated
    }


@handle_exceptions()
@router.post("/{application_id}/approve")
async def approve_application(
    application_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Approve application (admin only).

    Creates user with temp password and sends invite email.
    """
    result = await onboarding_manager.approve_application(
        application_id=application_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": "Application approved, invite email sent",
        "data": {
            "user_id": result["user_id"],
            "temp_password": result["temp_password"]
        }
    }


@handle_exceptions()
@router.post("/{application_id}/waitlist")
async def waitlist_application(
    application_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Waitlist application (admin only).

    Sends waitlist notification email.
    """
    result = await onboarding_manager.waitlist_application(
        application_id=application_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": "Application waitlisted, notification email sent",
        "data": result
    }


@handle_exceptions()
@router.post("/{application_id}/resend-invite")
async def resend_invite(
    application_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Resend invite for approved application (admin only).

    Generates new temp password and sends new invite email.
    """
    result = await onboarding_manager.resend_invite(
        application_id=application_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": "Invite resent successfully",
        "data": result
    }


# ============================================
# USER PROFILE COMPLETION
# ============================================


@handle_exceptions()
@router.post("/complete-profile")
async def complete_profile(
    request_body: CompleteProfileRequest
) -> Dict[str, Any]:
    """
    Complete user profile after first login with temp password.

    Sets permanent password and optional profile fields.
    """
    user = require_current_user()
    result = await onboarding_manager.complete_profile(
        user_id=user.user_id,
        new_password=request_body.new_password,
        display_name=request_body.display_name,
        phone_number=request_body.phone_number,
        job_title=request_body.job_title,
        company=request_body.company
    )

    return {
        "status": "success",
        "message": "Profile completed successfully",
        "data": result
    }
