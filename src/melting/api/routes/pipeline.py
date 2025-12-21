"""API routes for pipeline statistics and dashboard data"""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.users.user_manager import user_manager

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@handle_exceptions()
@router.get("/stats")
async def get_pipeline_stats(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get aggregated pipeline statistics for the current user.

    Returns counts by status for companies, jobs, contacts, and messages,
    plus recent activity (10 items).
    """
    stats = await user_manager.get_dashboard_stats(current_user.user_id)

    return {
        "status": "success",
        "data": stats
    }
