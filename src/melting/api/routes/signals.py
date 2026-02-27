"""
Signals API Routes

Public endpoints for fetching signals (funding/hiring news).
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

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
    offset: int = Query(0, ge=0),
    signal_type: Optional[str] = None,
    source: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get recent signals for the dashboard with pagination.

    Returns funding announcements, hiring signals, and company news
    from the last N days. Signals are marked with isTracked=true
    if the user is tracking that company.

    Args:
        days: Look back period (default 14 days)
        limit: Maximum signals to return (default 50)
        offset: Number of signals to skip (default 0)
        signal_type: Filter by signal type (funding, hiring, news)
        source: Filter by source (techcrunch, yc, builtin_nyc, etc.)
    """
    result = await signals_manager.get_filtered_signals(
        user_id=current_user.user_id,
        days=days,
        limit=limit,
        offset=offset,
        signal_type=signal_type,
        source=source,
    )

    return {
        "status": "success",
        "data": result.signals,
        "pagination": {
            "total_count": result.total_count,
            "offset": result.offset,
            "limit": result.limit,
            "has_more": result.has_more,
        },
    }
