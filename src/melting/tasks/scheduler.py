"""
Task Scheduler - V2

Runs scheduled tasks within the FastAPI app via APScheduler.
Starts with app lifespan, stops on shutdown.

Usage in FastAPI:
    from melting.tasks import start_scheduler, stop_scheduler

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await start_scheduler()
        yield
        await stop_scheduler()
"""

from typing import Any, Dict, List

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.infra.logging import app_logger

# Global scheduler instance
_scheduler: AsyncIOScheduler | None = None


# =============================================================================
# JOB REGISTRY
# =============================================================================


def _get_jobs() -> List[Dict[str, Any]]:
    """
    Get all scheduled jobs.

    Jobs are defined here to avoid circular imports (tasks import managers,
    managers import DAOs, etc.).
    """
    from melting.tasks.mcp_oauth_cleanup import run_mcp_oauth_cleanup
    from melting.tasks.sequence_processing import run_sequence_processing

    return [
        # Sequence processing - runs every 3 hours
        # 1. Scans Gmail inboxes to detect responses
        # 2. Updates contact statuses when responses detected
        # 3. (Future) Generates drafts for pending enrollments
        {
            "id": "sequence_processing",
            "name": "Sequence Processing",
            "func": run_sequence_processing,
            "trigger": CronTrigger(hour="0,3,6,9,12,15,18,21", minute=0),
        },
        # MCP OAuth cleanup - runs hourly
        # Cleans up expired authorization codes, tokens, and grace period data
        {
            "id": "mcp_oauth_cleanup",
            "name": "MCP OAuth Cleanup",
            "func": run_mcp_oauth_cleanup,
            "trigger": CronTrigger(minute=30),  # Every hour at :30
        },
    ]


# =============================================================================
# SCHEDULER LIFECYCLE
# =============================================================================


async def start_scheduler() -> None:
    """
    Start the scheduler.

    Call from FastAPI lifespan startup.
    """
    global _scheduler

    _scheduler = AsyncIOScheduler()

    jobs = _get_jobs()
    for job in jobs:
        _scheduler.add_job(
            job["func"],
            trigger=job["trigger"],
            id=job["id"],
            name=job["name"],
            replace_existing=True,
        )
        app_logger.info(f"Scheduled job: {job['name']} ({job['id']})")

    _scheduler.start()
    app_logger.info(f"Task scheduler started with {len(jobs)} jobs")


async def stop_scheduler() -> None:
    """
    Stop the scheduler.

    Call from FastAPI lifespan shutdown.
    """
    global _scheduler

    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        app_logger.info("Task scheduler stopped")


def get_scheduler() -> AsyncIOScheduler | None:
    """Get the current scheduler instance (for testing/debugging)."""
    return _scheduler
