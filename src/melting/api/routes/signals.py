"""
Signals API Routes

Public endpoints for fetching signals (funding/hiring news).
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from melting.api.response_handler import ResponseHandler, handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.signals_manager import signals_manager

router = APIRouter()


@router.get("/daily-activity")
@handle_exceptions
async def get_daily_activity(
    days: int = 7,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get daily activity counts for the activity tracker.

    Returns today's actions, streak count, and 7-day history
    across applications, emails, tasks, and contacts.
    """
    data = await signals_manager.get_daily_activity(
        user_id=current_user.user_id,
        days=days,
    )
    return ResponseHandler.success(data)


@router.get("")
@handle_exceptions
async def get_signals(
    days: Optional[int] = None,
    limit: int = 50,
    offset: int = Query(0, ge=0),
    signal_type: Optional[str] = None,
    source: Optional[str] = None,
    include_source_stats: bool = False,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get signals for the frontend with pagination.

    Returns funding announcements, hiring signals, and company news.
    Signals are marked with isTracked=true if the user is tracking that company.

    Args:
        days: Optional look-back window. Omit to return all signals.
        limit: Maximum signals to return (default 50)
        offset: Number of signals to skip (default 0)
        signal_type: Filter by signal type (funding, hiring, news)
        source: Filter by source (techcrunch, yc, builtin_nyc, etc.)
        include_source_stats: Include per-source signal counts
    """
    result = await signals_manager.get_filtered_signals(
        user_id=current_user.user_id,
        days=days,
        limit=limit,
        offset=offset,
        signal_type=signal_type,
        source=source,
    )

    response: Dict[str, Any] = {
        "status": "success",
        "data": result.signals,
        "pagination": {
            "total_count": result.total_count,
            "offset": result.offset,
            "limit": result.limit,
            "has_more": result.has_more,
        },
    }

    if include_source_stats:
        response["source_stats"] = await signals_manager.get_source_stats(
            user_id=current_user.user_id,
            days=days if days is not None else 30,
        )

    return response
