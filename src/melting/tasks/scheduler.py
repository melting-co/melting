"""
Task Scheduler - Runs scheduled tasks within the FastAPI app

Starts with the app via lifespan, stops on shutdown.
Add new scheduled tasks to JOBS list below.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.outreach.sequence_executor import generate_pending_drafts

# Global scheduler instance
_scheduler: AsyncIOScheduler | None = None


# =============================================================================
# SCHEDULED JOBS - Add new jobs here
# =============================================================================

JOBS = [
    # NOTE: daily_intelligence (company sourcing) runs locally via local_gallery_scraper.py
    # because startups.gallery blocks GCE datacenter IPs
    {
        "id": "inbox_monitoring",
        "name": "Daily Inbox Response Monitoring",
        "func": inbox_monitoring.run_daily_inbox_scan,
        "trigger": CronTrigger(hour=7, minute=0),  # 7:00 AM daily
    },
    # Sequence draft generator - runs every 3 hours
    {
        "id": "sequence_draft_generator",
        "name": "Sequence Draft Generator",
        "func": generate_pending_drafts,
        "trigger": CronTrigger(hour="0,3,6,9,12,15,18,21", minute=0),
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
