"""API routes for dashboard statistics"""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.users.dashboard_service import dashboard_service
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@handle_exceptions()
@router.get("/stats")
async def get_dashboard_stats(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get aggregated dashboard statistics for the current user.

    Returns counts by status for companies, jobs, contacts, and messages,
    plus recent activity (10 items).
    """
    stats = await dashboard_service.get_stats(current_user.user_id)

    return {
        "status": "success",
        "data": stats
    }
