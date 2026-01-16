"""
User API Routes - V2

Handles current user profile, resume, stats, and usage.
All operations are on the authenticated user (no user_id in path).

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, field_validator

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.user_manager import user_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class UpdateProfileRequest(BaseModel):
    """Update profile request"""

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_username: Optional[str] = None
    phone_number: Optional[str] = None
    # Profile fields (merged into profile JSONB)
    skills: Optional[List[str]] = None
    experience_years: Optional[int] = None
    job_search_stage: Optional[str] = None
    target_roles: Optional[List[str]] = None
    target_industries: Optional[List[str]] = None
    target_company_sizes: Optional[List[str]] = None
    salary_min: Optional[int] = None
    remote_preference: Optional[str] = None
    location_preferences: Optional[List[str]] = None

    @field_validator("experience_years")
    @classmethod
    def experience_years_not_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Years of experience cannot be negative")
        return v

    @field_validator("salary_min")
    @classmethod
    def salary_min_not_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Minimum salary cannot be negative")
        return v


class UpdatePreferencesRequest(BaseModel):
    """Update preferences request"""

    email_notifications: Optional[bool] = None
    daily_digest: Optional[bool] = None
    weekly_summary: Optional[bool] = None


# =============================================================================
# ROUTES
# =============================================================================


@router.get("/me")
@handle_exceptions
async def get_current_user_profile(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get current user's full context (profile, resume, gmail) and profile status."""
    context = await user_manager.get_user_context(current_user.user_id)
    profile_status = await user_manager.get_profile_status(current_user.user_id)

    return {
        "status": "success",
        "data": {
            **context,
            "profile_complete": profile_status.profile_complete,
            "missing_fields": profile_status.missing_fields,
        },
    }


@router.patch("/me")
@handle_exceptions
async def update_current_user_profile(
    request: UpdateProfileRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update current user's profile."""
    # Update basic info fields
    await user_manager.update_user_info(
        user_id=current_user.user_id,
        first_name=request.first_name,
        last_name=request.last_name,
        linkedin_url=request.linkedin_url,
        github_username=request.github_username,
        phone_number=request.phone_number,
    )

    # Build profile updates from remaining fields
    profile_updates = {}
    profile_fields = [
        "skills",
        "experience_years",
        "job_search_stage",
        "target_roles",
        "target_industries",
        "target_company_sizes",
        "salary_min",
        "remote_preference",
        "location_preferences",
    ]
    for field in profile_fields:
        value = getattr(request, field, None)
        if value is not None:
            profile_updates[field] = value

    if profile_updates:
        await user_manager.update_profile(current_user.user_id, profile_updates)

    # Return updated context
    context = await user_manager.get_user_context(current_user.user_id)

    return {
        "status": "success",
        "message": "Profile updated",
        "data": context,
    }


# =============================================================================
# RESUME
# =============================================================================


@router.get("/me/resume")
@handle_exceptions
async def get_resume(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get current user's resume info and download URL."""
    resume_info = await user_manager.get_resume_info(current_user.user_id)

    return {
        "status": "success",
        "data": resume_info,
    }


@router.post("/me/resume")
@handle_exceptions
async def upload_resume(
    file: UploadFile = File(...),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Upload resume (PDF or DOCX)."""
    content = await file.read()

    result = await user_manager.upload_resume(
        user_id=current_user.user_id,
        file_content=content,
        filename=file.filename or "resume",
    )

    return {
        "status": "success",
        "message": "Resume uploaded successfully",
        "data": result,
    }


@router.delete("/me/resume")
@handle_exceptions
async def delete_resume(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete current user's resume."""
    await user_manager.delete_resume(current_user.user_id)

    return {
        "status": "success",
        "message": "Resume deleted",
    }


# =============================================================================
# STATS & USAGE
# =============================================================================


@router.get("/me/stats")
@handle_exceptions
async def get_user_stats(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get dashboard/pipeline stats for current user.

    Returns counts of tracked companies, jobs by status, contacts, etc.
    """
    # Import here to avoid circular imports
    from melting.core.company_tracking_manager import company_tracking_manager
    from melting.core.job_tracking_manager import job_tracking_manager

    # Get company tracking counts
    company_counts = await company_tracking_manager.get_tracking_counts(current_user.user_id)

    # Get job tracking counts
    job_counts = await job_tracking_manager.get_status_counts(current_user.user_id)

    return {
        "status": "success",
        "data": {
            "companies": company_counts,
            "jobs": job_counts,
        },
    }


@router.get("/me/usage")
@handle_exceptions
async def get_user_usage(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get API usage stats for current user.

    Returns usage for Apollo, Gmail, LLM services.
    """
    # Import usage trackers
    from melting.core.usage_tracking.apollo_usage_tracker import apollo_usage_tracker
    from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker
    from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker

    apollo_usage = await apollo_usage_tracker.get_user_usage(current_user.user_id)
    gmail_usage = await gmail_usage_tracker.get_user_usage(current_user.user_id)
    llm_usage = await llm_usage_tracker.get_user_usage(current_user.user_id)

    return {
        "status": "success",
        "data": {
            "apollo": apollo_usage,
            "gmail": gmail_usage,
            "llm": llm_usage,
        },
    }


@router.patch("/me/preferences")
@handle_exceptions
async def update_preferences(
    request: UpdatePreferencesRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update user preferences."""
    preferences = {}
    if request.email_notifications is not None:
        preferences["email_notifications"] = request.email_notifications
    if request.daily_digest is not None:
        preferences["daily_digest"] = request.daily_digest
    if request.weekly_summary is not None:
        preferences["weekly_summary"] = request.weekly_summary

    if preferences:
        await user_manager.update_preferences(current_user.user_id, preferences)

    return {
        "status": "success",
        "message": "Preferences updated",
    }


# =============================================================================
# MCP API KEYS
# =============================================================================


class CreateMcpApiKeyRequest(BaseModel):
    """Request to create a new MCP API key."""

    name: str  # User-provided label (e.g., "Claude Desktop")


@router.post("/me/mcp-api-keys")
@handle_exceptions
async def create_mcp_api_key(
    request: CreateMcpApiKeyRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Create a new MCP API key.

    IMPORTANT: The full key is only returned once. Save it securely.
    """
    result = await user_manager.create_mcp_api_key(current_user.user_id, request.name)

    return {
        "status": "success",
        "data": result,
        "message": "API key created. Save this key - it won't be shown again.",
    }


@router.get("/me/mcp-api-keys")
@handle_exceptions
async def list_mcp_api_keys(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List all MCP API keys for the current user."""
    keys = await user_manager.get_mcp_api_keys(current_user.user_id)

    return {
        "status": "success",
        "data": keys,
    }


@router.delete("/me/mcp-api-keys/{key_id}")
@handle_exceptions
async def revoke_mcp_api_key(
    key_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Revoke an MCP API key."""
    revoked = await user_manager.revoke_mcp_api_key(current_user.user_id, key_id)

    if not revoked:
        return {
            "status": "error",
            "message": "API key not found or already revoked",
        }

    return {
        "status": "success",
        "message": "API key revoked",
    }
