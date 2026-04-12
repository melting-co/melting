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

from apscheduler.events import EVENT_JOB_ERROR, JobExecutionEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.infra.logging import app_logger
from melting.infra.sentry import capture_exception_with_context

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
    from melting.tasks.daily_digest import run_daily_digest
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
        # Daily digest - runs daily at 8:00 AM Eastern
        # Generates and emails personalized daily digests for all users
        # covering new signals, job updates, and recommended actions
        {
            "id": "daily_digest",
            "name": "Daily Digest",
            "func": run_daily_digest,
            "trigger": CronTrigger(hour=8, minute=0, timezone="US/Eastern"),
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


def _job_error_listener(event: JobExecutionEvent) -> None:
    """
    Handle job execution errors by capturing to Sentry.

    Called by APScheduler when a job raises an exception.
    """
    if event.exception:
        app_logger.error(
            f"Scheduled job '{event.job_id}' failed: {event.exception}",
            exc_info=event.exception,
        )
        capture_exception_with_context(
            event.exception,
            function_name=event.job_id,
            extra={"job_id": event.job_id, "scheduled_run_time": str(event.scheduled_run_time)},
        )


async def start_scheduler() -> None:
    """
    Start the scheduler.

    Call from FastAPI lifespan startup.
    """
    global _scheduler

    _scheduler = AsyncIOScheduler()

    # Add error listener for Sentry integration
    _scheduler.add_listener(_job_error_listener, EVENT_JOB_ERROR)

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
