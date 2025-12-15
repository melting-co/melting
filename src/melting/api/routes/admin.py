"""
Admin API Routes

Protected routes for admin operations. Only accessible by users with is_admin=true.
These routes are for internal Melting developers only.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.core.admin import get_admin_manager
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext
from melting.core.jobs.job_manager import job_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/admin")


class UpdateUserRequest(BaseModel):
    """Request model for updating user"""
    is_active: bool | None = None
    is_admin: bool | None = None


# ============================================
# USER MANAGEMENT
# ============================================


@handle_exceptions()
@router.get("/users")
async def list_users(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """List all users (admin only)"""
    admin_manager = get_admin_manager()
    users = await admin_manager.get_all_users()

    return {
        "status": "success",
        "data": {
            "users": users,
            "total": len(users)
        }
    }


@handle_exceptions()
@router.get("/users/{user_id}")
async def get_user(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get user details (admin only)"""
    admin_manager = get_admin_manager()
    user_details = await admin_manager.get_user_details(user_id)

    return {
        "status": "success",
        "data": user_details
    }


@handle_exceptions()
@router.put("/users/{user_id}")
async def update_user(
    user_id: str,
    request: UpdateUserRequest,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Modify user status flags like is_active or is_admin"""
    admin_manager = get_admin_manager()

    # Build update dict from non-None fields
    update_data = {}
    if request.is_active is not None:
        update_data["is_active"] = request.is_active
    if request.is_admin is not None:
        update_data["is_admin"] = request.is_admin

    updated_user = await admin_manager.update_user(
        user_id=user_id,
        admin_user_id=user.user_id,
        data=update_data
    )

    return {
        "status": "success",
        "message": "User updated successfully",
        "data": updated_user
    }


@handle_exceptions()
@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Hard delete user and cascade to all related data"""
    admin_manager = get_admin_manager()
    result = await admin_manager.delete_user(
        user_id=user_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": result["message"]
    }


@handle_exceptions()
@router.post("/users/{user_id}/reset-password")
async def reset_user_password(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Generate temporary password and require change on next login"""
    admin_manager = get_admin_manager()
    result = await admin_manager.reset_user_password(
        user_id=user_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "temporary_password": result["temporary_password"]
        }
    }


# ============================================
# USAGE STATS
# ============================================


@handle_exceptions()
@router.get("/usage")
async def get_platform_usage(
    period: str = "month",
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get platform-wide usage stats for all services (admin only).

    Query params:
        period: 'month' or 'day' (default: 'month')

    Returns:
        {
            "status": "success",
            "data": {
                "apollo": {
                    "units_used": 500,
                    "request_count": 50,
                    "user_count": 5,
                    "quota": {"limit": 1000, "remaining": 500}
                },
                "gmail": {
                    "units_used": 200,
                    "request_count": 200,
                    "user_count": 3,
                    "quota": null
                },
                "openai": {
                    "units_used": 50000,
                    "request_count": 100,
                    "user_count": 8,
                    "quota": {"limit": 100000, "remaining": 50000}
                },
                "period": "month",
                "period_value": "2025-12"
            }
        }
    """
    admin_manager = get_admin_manager()
    usage_stats = await admin_manager.get_platform_usage_stats(period=period)

    return {
        "status": "success",
        "data": usage_stats
    }


@handle_exceptions()
@router.get("/usage/{service_type}/by-user")
async def get_usage_by_user(
    service_type: str,
    period: str = "month",
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get per-user breakdown for a specific service (admin only).

    Path params:
        service_type: 'apollo', 'gmail', or 'openai'

    Query params:
        period: 'month' or 'day' (default: 'month')

    Returns:
        {
            "status": "success",
            "data": {
                "service_type": "apollo",
                "period": "month",
                "period_value": "2025-12",
                "users": [
                    {"user_id": "...", "username": "alice", "units_used": 150, "request_count": 15},
                    {"user_id": "...", "username": "bob", "units_used": 100, "request_count": 10}
                ]
            }
        }
    """
    admin_manager = get_admin_manager()
    usage_by_user = await admin_manager.get_usage_by_user(
        service_type=service_type,
        period=period
    )

    return {
        "status": "success",
        "data": usage_by_user
    }


# ============================================
# CAREER PAGE SCRAPING
# ============================================


@handle_exceptions()
@router.get("/career-scrape/pending")
async def get_pending_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies pending career page scrape."""
    companies = await job_manager.get_pending_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.get("/career-scrape/failed")
async def get_failed_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies that failed career page scraping."""
    companies = await job_manager.get_failed_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.get("/career-scrape/no-jobs")
async def get_no_jobs_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies where scrape succeeded but found 0 jobs (may need review)."""
    companies = await job_manager.get_no_jobs_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.post("/career-scrape/{company_id}")
async def run_career_scrape_for_company(
    company_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Manually trigger career page scrape for a single company."""
    result = await job_manager.scrape_single_company(company_id)

    return {
        "status": "success",
        "message": f"Scraped {result['jobs_found']} jobs from {result['company_name']}",
        "data": result
    }


@handle_exceptions()
@router.post("/career-scrape/{company_id}/reset")
async def reset_failed_career_scrape(
    company_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Reset a failed company back to pending status for retry."""
    result = await job_manager.reset_failed_career_scrape(company_id)

    return {
        "status": "success",
        "message": f"Reset {result['company_name']} to pending status",
        "data": result
    }
