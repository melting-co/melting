"""
Task Scheduler - Runs scheduled tasks within the FastAPI app

Starts with the app via lifespan, stops on shutdown.
Add new scheduled tasks to JOBS list below.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.tasks import career_scraping, company_sourcing

# Global scheduler instance
_scheduler: AsyncIOScheduler | None = None


# =============================================================================
# SCHEDULED JOBS - Add new jobs here
# =============================================================================

JOBS = [
    {
        "id": "daily_intelligence",
        "name": "Daily Intelligence Pipeline",
        "func": company_sourcing.run_daily_sourcing,
        "trigger": CronTrigger(hour=6, minute=0),  # 6:00 AM daily
    },
    {
        "id": "inbox_monitoring",
        "name": "Daily Inbox Response Monitoring",
        "func": inbox_monitoring.run_daily_inbox_scan,
        "trigger": CronTrigger(hour=7, minute=0),  # 7:00 AM daily
    },
    # DEPRECATED: Career scrapes are now on-demand via job queue
    # See plans/scraping_service/on-demand/job-queue-implementation.md
    # {
    #     "id": "nightly_career_scrape",
    #     "name": "Nightly Career Page Scrape",
    #     "func": career_scraping.process_pending_career_scrapes,
    #     "trigger": CronTrigger(hour=2, minute=0),  # 2:00 AM nightly
    # },
]


# =============================================================================
# Scheduler lifecycle
# =============================================================================

async def start_scheduler() -> None:
    """Start the scheduler (call from app lifespan startup)."""
    global _scheduler

    _scheduler = AsyncIOScheduler()

    for job in JOBS:
        _scheduler.add_job(
            job["func"],
            trigger=job["trigger"],
            id=job["id"],
            name=job["name"],
            replace_existing=True,
        )
        app_logger.info(f"Scheduled job: {job['name']} ({job['id']})")

    _scheduler.start()
    app_logger.info(f"Task scheduler started with {len(JOBS)} jobs")


async def stop_scheduler() -> None:
    """Stop the scheduler (call from app lifespan shutdown)."""
    global _scheduler

    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        app_logger.info("Task scheduler stopped")
