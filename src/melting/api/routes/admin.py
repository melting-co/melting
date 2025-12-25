"""
Admin API Routes

Protected routes for admin operations. Only accessible by users with is_admin=true.
These routes are for internal Melting developers only.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.admin import get_admin_manager
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext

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
# SCRAPING VISIBILITY
# ============================================


@handle_exceptions()
@router.get("/scraping/problems")
async def get_problematic_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get companies with problematic scrape results (admin only).

    Returns:
        {
            "status": "success",
            "data": {
                "failed": {
                    "companies": [...],
                    "total": 5
                },
                "no_jobs": {
                    "companies": [...],
                    "total": 12
                }
            }
        }
    """
    admin_manager = get_admin_manager()
    result = await admin_manager.get_problematic_scrapes()

    return {
        "status": "success",
        "data": result
    }
