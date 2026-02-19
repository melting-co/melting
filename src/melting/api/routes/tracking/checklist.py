"""
Checklist API Routes

Aggregated checklist for the dashboard.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.checklist_manager import checklist_manager

router = APIRouter()


@router.get("")
@handle_exceptions
async def get_checklist(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get aggregated checklist items for the dashboard.

    Returns actionable items across all tracked jobs and contacts:
    - respond: Contacts who replied but need response
    - interview: Jobs with upcoming interviews
    - review: Applications ready to review
    - email: Pending outreach drafts
    - apply: Saved jobs to apply to
    """
    result = await checklist_manager.get_checklist(current_user.user_id)

    return {
        "status": "success",
        "data": result,
    }
