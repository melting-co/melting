"""
Task Scheduler - Runs scheduled tasks within the FastAPI app

Starts with the app via lifespan, stops on shutdown.
Add new scheduled tasks to JOBS list below.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.core.infrastructure.logging import app_logger

# Global scheduler instance
_scheduler: AsyncIOScheduler | None = None


# =============================================================================
# SCHEDULED JOBS - Add new jobs here
# =============================================================================

JOBS = [
    {
        "id": "daily_scrape",
        "name": "Daily Intelligence - Scrape and Queue",
        "func": "melting.tasks.daily_intelligence.scrape_and_queue:main",
        "trigger": CronTrigger(hour=6, minute=0),  # 6:00 AM daily
    },
    {
        "id": "daily_enrich",
        "name": "Daily Intelligence - Process Queue",
        "func": "melting.tasks.daily_intelligence.process_enrichment_queue:main",
        "trigger": CronTrigger(hour=6, minute=30),  # 6:30 AM daily
    },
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
