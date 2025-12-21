"""API routes for intelligence and discovery reports"""
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.sourcing import sourcing_manager

router = APIRouter(prefix="/api/reports", tags=["reports"])


@handle_exceptions()
@router.get("/discovery")
async def get_discovery_reports(
    limit: int = Query(10, ge=1, le=100),
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get daily intelligence reports.

    Returns reports from the scraping pipeline showing
    newly discovered companies, funding news, and hiring signals.
    """
    data = await sourcing_manager.get_reports(limit=limit)

    return {
        "status": "success",
        "data": data
    }
