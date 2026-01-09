"""
Task Scheduler - Runs scheduled tasks within the FastAPI app

Starts with the app via lifespan, stops on shutdown.
Add new scheduled tasks to JOBS list below.
"""

from typing import Any, Dict

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from melting.core.infrastructure.logging import app_logger

# Global scheduler instance
_scheduler: AsyncIOScheduler | None = None


# =============================================================================
# Sequence Processing Task
# =============================================================================


async def run_sequence_processing() -> Dict[str, Any]:
    """
    Main entry point for scheduled sequence processing.

    Order matters:
    1. Scan inboxes first (detect responses, mark as ENGAGED)
    2. Then process enrollments (won't generate drafts for engaged contacts)
    """
    from melting.core.dao.users_dao import users_dao
    from melting.core.outreach.inbox_monitoring import inbox_monitoring
    from melting.core.outreach.sequence_manager import sequence_manager

    app_logger.info("Starting sequence processing run")

    # 1. Scan all user inboxes
    users = await users_dao.get_users_with_gmail_connected()
    app_logger.info(f"Scanning inboxes for {len(users)} users with Gmail")

    users_scanned = 0
    total_responses = 0
    users_failed = 0

    for user in users:
        user_id = str(user["id"])
        try:
            result = await inbox_monitoring.scan_user_inbox(user_id)
            total_responses += result["responses_detected"]
            users_scanned += 1
        except Exception as e:
            app_logger.warning(f"Failed to scan inbox for user {user_id}: {e}")
            users_failed += 1

    inbox_stats = {
        "users_scanned": users_scanned,
        "total_responses": total_responses,
        "users_failed": users_failed,
    }
    app_logger.info(f"Inbox scan complete: {inbox_stats}")

    # 2. Process pending enrollments
    enrollment_stats = await sequence_manager.process_pending_enrollments()
    app_logger.info(f"Enrollment processing complete: {enrollment_stats}")

    return {
        "inbox": inbox_stats,
        "enrollments": enrollment_stats,
    }


# =============================================================================
# SCHEDULED JOBS - Add new jobs here
# =============================================================================

JOBS = [
    # NOTE: daily_intelligence (company sourcing) runs locally via local_gallery_scraper.py
    # because startups.gallery blocks GCE datacenter IPs

    # Sequence processing - runs every 3 hours
    # 1. Scans Gmail inboxes to detect responses
    # 2. Auto-exhausts enrollments past response window
    # 3. Generates drafts for pending enrollments
    {
        "id": "sequence_processing",
        "name": "Sequence Processing",
        "func": run_sequence_processing,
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
