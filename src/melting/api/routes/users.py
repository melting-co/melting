"""API routes for user information"""
from typing import Any, Dict

from fastapi import APIRouter, Depends, File, UploadFile

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.response_handler import handle_exceptions
from melting.core.users.user_manager import user_manager

router = APIRouter(prefix="/api/users", tags=["users"])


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
@router.get("/resume")
async def get_resume_info(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get resume metadata (filename, size, upload date).

    Returns:
        {
            "status": "success",
            "data": {
                "fileName": "resume.pdf",
                "uploadedAt": "2025-11-24T...",
                "sizeBytes": 12345
            }
        }
        or {"status": "failed", "message": "No resume found"} if no resume
    """
    resume_info = await user_manager.get_resume_info(current_user.user_id)

    if not resume_info:
        return {"status": "failed", "message": "No resume found"}

    return {"status": "success", "data": resume_info}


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
    file_content = await file.read()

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
# DETAILS MANAGEMENT
# ============================================


@handle_exceptions()
@router.get("/details")
async def get_details(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get user details.

    Returns:
        {
            "status": "success",
            "data": {
                "profile": {...},
                "job_preferences": {...},
                "email_preferences": {...},
                "skills": [...]
            }
        }
    """
    context = await user_manager.get_user_context(current_user.user_id)
    details = context.get("details") or {
        "profile": {},
        "job_preferences": {"titles": [], "locations": []},
        "email_preferences": {"tone": "professional"},
        "skills": []
    }
    return {"status": "success", "data": details}


@handle_exceptions()
@router.put("/details")
async def update_details(
    data: Dict[str, Any],
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update user details (merges with existing).

    Request body example:
        {
            "profile": {
                "full_name": "Davis Cohen",
                "linkedin_url": "linkedin.com/in/Davis-Cohen",
                "github_username": "daviscohen"
            },
            "job_preferences": {
                "titles": ["Backend Engineer"],
                "salary_min": 150000
            },
            "email_preferences": {
                "tone": "professional"
            }
        }

    Returns:
        {
            "status": "success",
            "data": {"details": {...}}  // Full merged details
        }
    """
    updated_details = await user_manager.update_details(
        user_id=current_user.user_id,
        details=data,
    )

    return {"status": "success", "data": {"details": updated_details}}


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
                "resume_text": "...",
                "preferences": {...}
            }
        }
    """
    context = await user_manager.get_user_context(current_user.user_id)
    return {"status": "success", "data": context}
