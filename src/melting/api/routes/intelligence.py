"""API routes for daily intelligence pipeline"""
import asyncio
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import AuthorizationException
from melting.core.infrastructure.logging import app_logger
from melting.core.intelligence.intelligence_manager import intelligence_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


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
    data = await intelligence_manager.get_reports(limit=limit)

    return {
        "status": "success",
        "data": data
    }


@handle_exceptions()
@router.post("/daily-intelligence/run")
async def run_daily_intelligence(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Manually trigger the full daily intelligence pipeline (admin only)."""
    if not current_user.is_admin:
        raise AuthorizationException("Admin access required")

    app_logger.info(f"Admin {current_user.user_id} manually triggered daily intelligence pipeline")

    async def run_pipeline():
        try:
            await intelligence_manager.run_daily_intelligence()
            app_logger.info("Daily intelligence pipeline completed successfully")
        except Exception as e:
            app_logger.error(f"Daily intelligence pipeline failed: {e}", exc_info=True)

    # Fire and forget - returns immediately
    asyncio.create_task(run_pipeline())

    return {"status": "success", "message": "Pipeline started in background"}
