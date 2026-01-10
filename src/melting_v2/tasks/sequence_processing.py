"""
Sequence Processing Task - V2

Scheduled task that:
1. Scans user inboxes for responses (marks contacts as engaged)
2. (Future) Processes pending enrollments and generates drafts

Runs every 3 hours via APScheduler.
"""

from typing import Any, Dict

from melting_v2.core.contact_relationship_manager import contact_relationship_manager
from melting_v2.core.dao.users_dao import users_dao
from melting_v2.infra.logging import app_logger


async def run_sequence_processing() -> Dict[str, Any]:
    """
    Main entry point for scheduled sequence processing.

    Order:
    1. Scan all user inboxes first (detect responses, mark as engaged)
    2. (Future) Process enrollments (won't generate drafts for engaged contacts)

    Returns:
        {
            "inbox": {
                "users_scanned": N,
                "total_responses": N,
                "users_failed": N,
            }
        }
    """
    app_logger.info("Starting sequence processing run")

    inbox_stats = await _scan_all_inboxes()

    app_logger.info(f"Sequence processing complete: {inbox_stats}")

    return {"inbox": inbox_stats}


async def _scan_all_inboxes() -> Dict[str, Any]:
    """
    Scan inboxes for all users with Gmail connected.

    Returns:
        {
            "users_scanned": N,
            "total_responses": N,
            "users_failed": N,
        }
    """
    # Get users with Gmail connected
    users = await users_dao.get_users_with_gmail_connected()
    app_logger.info(f"Scanning inboxes for {len(users)} users with Gmail")

    users_scanned = 0
    total_responses = 0
    users_failed = 0

    for user in users:
        user_id = str(user["id"])
        try:
            result = await contact_relationship_manager.process_inbox_responses(user_id)
            total_responses += result["responses_detected"]
            users_scanned += 1
        except Exception as e:
            app_logger.warning(f"Failed to scan inbox for user {user_id}: {e}")
            users_failed += 1

    return {
        "users_scanned": users_scanned,
        "total_responses": total_responses,
        "users_failed": users_failed,
    }
