"""API routes for user information and dashboard"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.users.user_manager import user_manager

router = APIRouter(prefix="/api/users", tags=["users"])


# ============================================
# PROFILE REQUEST MODELS
# ============================================


class GenerateProfileRequest(BaseModel):
    """Request to generate user profile."""
    preferences: Optional[Dict[str, Any]] = None  # Optional user-provided preferences
    anything_else: Optional[str] = None  # Ephemeral context for generation (not stored)


class UpdateProfileRequest(BaseModel):
    """Request to update profile fields."""
    updates: Dict[str, Any]

# File upload size limits
MAX_RESUME_SIZE = 10 * 1024 * 1024  # 10MB

# ============================================
# ACTIVITY TRACKING
# ============================================


@handle_exceptions()
@router.get("/me/usage")
async def get_user_usage(
    period: str = "month",
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get detailed usage breakdown for current user across all services.

    Query params:
        period: 'month' or 'day' (default: 'month')

    Returns:
        {
            "status": "success",
            "data": {
                "apollo": {
                    "units_used": 150,
                    "request_count": 15,
                    "quota": {
                        "user_remaining": 50,
                        "user_limit": 200
                    },
                    "operations": {
                        "enrich_organization": {"units": 80, "requests": 8},
                        "search_people": {"units": 70, "requests": 7}
                    }
                },
                "gmail": {
                    "units_used": 45,
                    "request_count": 45,
                    "quota": null,
                    "operations": {
                        "send_email": {"units": 30, "requests": 30},
                        "list_messages": {"units": 10, "requests": 10}
                    }
                },
                "openai": {
                    "units_used": 15000,
                    "request_count": 10,
                    "quota": {
                        "user_remaining": 5000,
                        "user_limit": 20000
                    },
                    "operations": {
                        "chat_completion": {"units": 15000, "requests": 10}
                    }
                },
                "period": "month",
                "period_value": "2025-12"
            }
        }
    """
    usage_details = await user_manager.get_user_usage_details(
        current_user.user_id,
        period=period
    )

    return {
        "status": "success",
        "data": usage_details
    }


# ============================================
# APOLLO.IO CREDIT INFORMATION
# ============================================

@handle_exceptions()
@router.get("/me/apollo-credits")
async def get_apollo_credits_info(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get Apollo credit usage information for current user.

    Returns global pool remaining and user's personal quota remaining.

    Returns:
        {
            "status": "success",
            "data": {
                "global_remaining": 750,
                "user_remaining": 180,
                "global_limit": 1000,
                "user_limit": 200,
                "global_used": 250,
                "user_used": 20,
                "period": "month"
            }
        }
    """
    from melting.core.usage_tracking.apollo_usage_tracker import apollo_usage_tracker

    credit_info = await apollo_usage_tracker.get_remaining_quota(current_user.user_id)

    return {
        "status": "success",
        "data": credit_info
    }


# ============================================
# RESUME MANAGEMENT
# ============================================


@handle_exceptions()
@router.post("/resume")
async def upload_resume(
    file: UploadFile = File(...),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Upload resume file (PDF or DOCX).

    Returns:
        {
            "status": "success",
            "data": {
                "filename": "resume.pdf",
                "file_size_bytes": 12345,
                "extracted_chars": 1234,
                "download_url": "https://...",
                "uploaded_at": "2025-11-24T...",
                "warning": "Text extraction failed" (optional, only if extraction fails)
            }
        }
    """
    # Validate file size before reading
    # Note: file.size may not be available, so we read and check
    file_content = await file.read()

    if len(file_content) > MAX_RESUME_SIZE:
        raise ValidationException(
            f"File size exceeds maximum allowed size of {MAX_RESUME_SIZE // (1024 * 1024)}MB. "
            f"Your file is {len(file_content) // (1024 * 1024)}MB."
        )

    result = await user_manager.upload_resume(
        user_id=current_user.user_id,
        file_content=file_content,
        filename=file.filename,
        content_type=file.content_type,
    )

    return {"status": "success", "data": result}


@handle_exceptions()
@router.get("/resume/download")
async def get_resume_download_url(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get download URL for resume.

    Returns:
        {
            "status": "success",
            "data": {"download_url": "https://..."}
        }
    """
    url = await user_manager.get_resume_download_url(current_user.user_id)

    if not url:
        return {"status": "failed", "message": "No resume found"}

    return {"status": "success", "data": {"download_url": url}}


@handle_exceptions()
@router.delete("/resume")
async def delete_resume(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Delete user's resume.

    Returns:
        {"status": "success", "message": "Resume deleted successfully"}
    """
    await user_manager.delete_resume(current_user.user_id)
    return {"status": "success", "message": "Resume deleted successfully"}


# ============================================
# PREFERENCES MANAGEMENT
# ============================================


@handle_exceptions()
@router.put("/preferences")
async def update_preferences(
    data: Dict[str, Any],
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update user preferences (merges with existing).

    Request body example:
        {
            "job": {
                "titles": ["Backend Engineer"],
                "locations": ["San Francisco, CA"],
                "salaryMin": 150000
            },
            "email": {
                "tone": "professional",
                "signature": "Best regards,\\nDavis"
            }
        }

    Returns:
        {
            "status": "success",
            "data": {"preferences": {...}}  // Full merged preferences
        }
    """
    updated_preferences = await user_manager.update_preferences(
        user_id=current_user.user_id,
        preferences=data,
    )

    return {"status": "success", "data": {"preferences": updated_preferences}}


@handle_exceptions()
@router.put("/info")
async def update_user_info(
    data: Dict[str, Any],
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update user's basic info (top-level columns).

    Request body example:
        {
            "first_name": "Davis",
            "last_name": "Cohen",
            "linkedin_url": "https://linkedin.com/in/davis-cohen",
            "github_username": "daviscohen",
            "phone_number": "+1 555-123-4567"
        }

    Only non-null values are updated.

    Returns:
        {
            "status": "success",
            "message": "User info updated"
        }
    """
    await user_manager.update_user_info(
        user_id=current_user.user_id,
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        linkedin_url=data.get("linkedin_url"),
        github_username=data.get("github_username"),
        phone_number=data.get("phone_number"),
    )

    return {"status": "success", "message": "User info updated"}


@handle_exceptions()
@router.get("/context")
async def get_user_context(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get full user context (for AI features).

    Returns:
        {
            "status": "success",
            "data": {
                "first_name": "Davis",
                "last_name": "Cohen",
                "linkedin_url": "...",
                "github_username": "...",
                "gmail_email": "...",
                "resume_text": "...",
                "preferences": {
                    "job": {"titles": [...], "locations": [...], "salaryMin": ...},
                    "email": {"tone": "...", "signature": "..."}
                },
                "ai_profile": {...}
            }
        }
    """
    context = await user_manager.get_user_context(current_user.user_id)
    return {"status": "success", "data": context}


# ============================================
# SETTINGS CONSOLIDATION
# ============================================


@handle_exceptions()
@router.get("/settings")
async def get_user_settings(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Consolidated endpoint for all user settings data.

    Returns user info, preferences, resume info, and Gmail status in one request.
    Uses asyncio.gather with return_exceptions=True for graceful degradation.

    Returns:
        {
            "status": "success",
            "data": {
                "user_info": {first_name, last_name, linkedin_url, github_username, phone_number},
                "preferences": {job: {...}, email: {...}},
                "resume_info": {...} or null,
                "gmail_status": {...},
                "errors": {
                    "user_info": error_message or null,
                    "preferences": error_message or null,
                    "resume": error_message or null,
                    "gmail": error_message or null
                }
            }
        }
    """
    import asyncio

    from melting.core.infrastructure.logging import app_logger

    user_id = current_user.user_id

    # Fetch all data in parallel at backend level
    # Use return_exceptions=True to allow partial success
    results = await asyncio.gather(
        user_manager.get_user_context(user_id),
        user_manager.get_resume_info(user_id),
        user_manager.get_gmail_credentials(user_id),
        return_exceptions=True
    )

    # Process results with graceful error handling
    user_context = results[0] if not isinstance(results[0], Exception) else None
    resume_info = results[1] if not isinstance(results[1], Exception) else None
    gmail_creds = results[2] if not isinstance(results[2], Exception) else None

    # Extract user_info and preferences from user context
    user_info = None
    preferences = None
    if user_context:
        user_info = {
            "first_name": user_context.get("first_name"),
            "last_name": user_context.get("last_name"),
            "linkedin_url": user_context.get("linkedin_url"),
            "github_username": user_context.get("github_username"),
            "phone_number": user_context.get("phone_number"),
        }
        prefs = user_context.get("preferences") or {}
        preferences = {
            "job": prefs.get("job") or {"titles": [], "locations": []},
            "email": prefs.get("email") or {"tone": "professional"},
        }

    # Format Gmail status
    gmail_status = {"connected": False}
    if gmail_creds:
        gmail_status = {
            "connected": True,
            "email": gmail_creds.get("gmail_email"),
            "connected_at": gmail_creds.get("connected_at").isoformat()
            if gmail_creds.get("connected_at")
            else None,
        }

    # Build error details
    errors = {
        "user_info": str(results[0]) if isinstance(results[0], Exception) else None,
        "preferences": str(results[0]) if isinstance(results[0], Exception) else None,
        "resume": str(results[1]) if isinstance(results[1], Exception) else None,
        "gmail": str(results[2]) if isinstance(results[2], Exception) else None,
    }

    # Log warnings for partial failures
    if any(errors.values()):
        app_logger.warning(
            f"Partial settings load failure for user {user_id}: {errors}"
        )

    return {
        "status": "success",
        "data": {
            "user_info": user_info,
            "preferences": preferences,
            "resume_info": resume_info,
            "gmail_status": gmail_status,
            "errors": errors
        }
    }


# ============================================
# PROFILE MANAGEMENT
# ============================================


@router.post("/profile/generate")
@handle_exceptions()
async def generate_profile(
    request: GenerateProfileRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Generate user profile from resume, preferences, and additional context.

    Requires resume to be uploaded first. Uses LLM to generate structured profile
    from all available data: resume + preferences + anything_else.

    Note: anything_else is ephemeral - used only for generation, not stored.

    Returns:
        {
            "status": "success",
            "data": {
                "profile": { ... UserProfile ... }
            }
        }
    """
    # Get user's resume
    user_data = await user_manager.get_user_context(current_user.user_id)
    resume_text = user_data.get("resume_text")

    if not resume_text:
        raise ValidationException("Please upload your resume before generating a profile")

    # Generate profile (merges resume + preferences + anything_else)
    # Note: generate_profile saves to database internally
    profile = await user_manager.generate_profile(
        user_id=current_user.user_id,
        resume_text=resume_text,
        preferences=request.preferences,
        anything_else=request.anything_else,
    )

    return {
        "status": "success",
        "data": {
            "profile": profile.model_dump(),
        },
    }


@router.get("/profile")
@handle_exceptions()
async def get_profile(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get user's current AI profile (LLM-generated).

    Returns:
        {
            "status": "success",
            "data": {
                "profile": { ... UserProfile ... } or null
            }
        }
    """
    profile = await user_manager.get_ai_profile(current_user.user_id)

    return {
        "status": "success",
        "data": {
            "profile": profile,
        },
    }


@router.patch("/profile")
@handle_exceptions()
async def update_profile(
    request: UpdateProfileRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update specific fields in user's AI profile.

    User can edit any field after generation.

    Returns:
        {
            "status": "success",
            "data": {
                "profile": { ... updated UserProfile ... }
            }
        }
    """
    profile = await user_manager.update_ai_profile(
        user_id=current_user.user_id,
        updates=request.updates,
    )

    return {
        "status": "success",
        "data": {
            "profile": profile.model_dump(),
        },
    }


