"""
Signals API Routes

Public endpoints for fetching signals (funding/hiring news).
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.signals_manager import signals_manager

router = APIRouter()


@router.get("")
@handle_exceptions
async def get_recent_signals(
    days: int = 14,
    limit: int = 50,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get recent signals for the dashboard.

    Returns funding announcements, hiring signals, and company news
    from the last N days. Signals are marked with isTracked=true
    if the user is tracking that company.

    Args:
        days: Look back period (default 14 days)
        limit: Maximum signals to return (default 50)
    """
    signals = await signals_manager.get_recent_signals(
        user_id=current_user.user_id,
        days=days,
        limit=limit,
    )

    return {
        "status": "success",
        "data": signals,
    }
