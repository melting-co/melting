"""API routes for notifications"""
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.response_handler import handle_exceptions
from melting.core.users.dashboard_view import dashboard_view

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@handle_exceptions()
@router.get("/daily-outreach-reports")
async def get_daily_outreach_reports(
    days: int = Query(default=7, ge=1, le=30),
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get recent daily outreach report notifications for the current user.

    Returns the last N days of daily outreach reports (default: 7 days).
    Each report contains respondents, contacts needing follow-up, and dead leads.
    """
    reports = await dashboard_view.get_outreach_reports(
        user_id=current_user.user_id,
        days=days
    )

    return {
        "status": "success",
        "data": {
            "reports": reports
        }
    }
