"""Admin endpoint for manually triggering the daily intelligence pipeline"""
import asyncio

from fastapi import APIRouter, Depends

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import AuthorizationException
from melting.core.infrastructure.logging import app_logger
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/admin/scheduler", tags=["admin"])


@handle_exceptions()
@router.post("/run-daily-intelligence")
async def run_daily_intelligence(
    current_user: RequestContext = Depends(get_current_user)
):
    """Manually trigger the full daily intelligence pipeline (admin only)."""
    if not current_user.is_admin:
        raise AuthorizationException("Admin access required")

    app_logger.info(f"Admin {current_user.user_id} manually triggered daily intelligence pipeline")

    async def run_pipeline():
        from melting.tasks.daily_intelligence.process_enrichment_queue import (
            main as enrich_main,
        )
        from melting.tasks.daily_intelligence.scrape_and_queue import (
            main as scrape_main,
        )
        try:
            await scrape_main()
            await enrich_main()
            app_logger.info("Daily intelligence pipeline completed successfully")
        except Exception as e:
            app_logger.error(f"Daily intelligence pipeline failed: {e}", exc_info=True)

    # Fire and forget - returns immediately
    asyncio.create_task(run_pipeline())

    return {"status": "success", "message": "Pipeline started in background"}
