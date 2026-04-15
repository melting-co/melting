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
    """Update profile request - supports both legacy and new field names."""

    # User info (not profile JSONB)
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_username: Optional[str] = None
    phone_number: Optional[str] = None

    # WHO (identity)
    background: Optional[str] = None
    top_skills: Optional[List[str]] = None
    experience_years: Optional[int] = None
    seniority: Optional[str] = None
    function: Optional[str] = None

    # WHAT (targets)
    target_roles: Optional[List[str]] = None
    min_salary: Optional[int] = None
    remote_preference: Optional[str] = None
    locations: Optional[List[str]] = None
    company_stages: Optional[List[str]] = None
    company_sizes: Optional[List[str]] = None
    industries: Optional[List[str]] = None

    # HOW (outreach)
    pitch: Optional[str] = None
    differentiators: Optional[List[str]] = None
    tone: Optional[str] = None

    # WHY (motivation)
    goals: Optional[List[str]] = None
    values: Optional[List[str]] = None

    # APPLICATION DEFAULTS (demographic/compliance)
    current_location: Optional[str] = None
    gender: Optional[str] = None
    race_ethnicity: Optional[str] = None
    veteran_status: Optional[str] = None
    disability_status: Optional[str] = None
    work_authorization: Optional[str] = None
    requires_sponsorship: Optional[bool] = None
    over_18: Optional[bool] = None

    # Legacy field names (for backwards compatibility)
    skills: Optional[List[str]] = None
    salary_min: Optional[int] = None
    location_preferences: Optional[List[str]] = None
    target_industries: Optional[List[str]] = None
    target_company_sizes: Optional[List[str]] = None
    job_search_stage: Optional[str] = None

    @field_validator("experience_years")
    @classmethod
    def experience_years_not_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Years of experience cannot be negative")
        return v

    @field_validator("min_salary", "salary_min")
    @classmethod
    def salary_not_negative(cls, v):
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
    # Update basic info fields - only pass explicitly provided fields
    info_kwargs: Dict[str, Any] = {"user_id": current_user.user_id}
    for field in ["first_name", "last_name", "linkedin_url", "github_username", "phone_number"]:
        if field in request.model_fields_set:
            info_kwargs[field] = getattr(request, field)
    await user_manager.update_user_info(**info_kwargs)

    # Build profile updates from remaining fields
    profile_updates = {}

    # New field names (preferred)
    new_profile_fields = [
        "background",
        "top_skills",
        "experience_years",
        "seniority",
        "function",
        "target_roles",
        "min_salary",
        "remote_preference",
        "locations",
        "company_stages",
        "company_sizes",
        "industries",
        "pitch",
        "differentiators",
        "tone",
        "goals",
        "values",
        "current_location",
        "gender",
        "race_ethnicity",
        "veteran_status",
        "disability_status",
        "work_authorization",
        "requires_sponsorship",
        "over_18",
    ]
    for field in new_profile_fields:
        if field in request.model_fields_set:
            profile_updates[field] = getattr(request, field)

    # Legacy field names (for backwards compatibility)
    legacy_mappings = {
        "skills": "top_skills",
        "salary_min": "min_salary",
        "location_preferences": "locations",
        "target_industries": "industries",
        "target_company_sizes": "company_sizes",
    }
    for legacy_field, new_field in legacy_mappings.items():
        value = getattr(request, legacy_field, None)
        # Only use legacy if new field wasn't provided
        if value is not None and new_field not in profile_updates:
            profile_updates[new_field] = value

    # Pass through job_search_stage as-is (not renamed)
    if request.job_search_stage is not None:
        profile_updates["job_search_stage"] = request.job_search_stage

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

    company_result = await company_tracking_manager.get_tracked_companies(
        user_id=current_user.user_id,
    )
    job_result = await job_tracking_manager.get_tracked_jobs(
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "data": {
            "companies": company_result.interest_counts,
            "jobs": job_result.status_counts,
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


@router.get("/me/credits")
@handle_exceptions
async def get_user_credits(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get credit balance and total agent spend for current user."""
    credits = await user_manager.get_credits(current_user.user_id)
    return {"status": "success", "data": credits}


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
