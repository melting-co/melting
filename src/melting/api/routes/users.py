"""API routes for user information"""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/users", tags=["users"])


# ============================================
# APOLLO.IO CREDIT INFORMATION
# ============================================

@handle_exceptions()
@router.get("/me/apollo-credits")
async def get_apollo_credits_info(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get Apollo credit usage information for current user.

    Returns global pool remaining and user's personal quota remaining.

    Returns:
        {
            "status": "success",
            "data": {
                "global_remaining": 750,
                "user_remaining": 180,
                "global_limit": 1000,
                "user_quota": 200,
                "global_used": 250,
                "user_used": 20
            }
        }
    """
    from melting.core.apollo_credit_tracker import apollo_usage_tracker

    credit_info = await apollo_usage_tracker.get_remaining_credits(current_user.user_id)

    return {
        "status": "success",
        "data": credit_info
    }
