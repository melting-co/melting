"""API routes for daily intelligence reports"""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.reporter_manager import reporter_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/reports", tags=["reports"])


@handle_exceptions()
@router.get("/daily-intelligence")
async def get_daily_intelligence(
    limit: int,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get daily intelligence reports.

    Returns reports from the scraping pipeline showing
    newly discovered companies, funding news, and hiring signals.

    Args:
        limit: Number of reports to return (must be <= total available)
    """
    data = await reporter_manager.get_reports(limit=limit)

    return {
        "status": "success",
        "data": data
    }
