"""
Sequence Processing Task - V2

Scheduled task that:
1. Scans user inboxes for responses (marks contacts as engaged)
2. Advances contacts to next sequence step when next_step_at has passed

Runs every 3 hours via APScheduler.
"""

from typing import Any, Dict

from melting_v2.core.contact_relationship_manager import contact_relationship_manager
from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao
from melting_v2.core.dao.users_dao import users_dao
from melting_v2.infra.logging import app_logger


async def run_sequence_processing() -> Dict[str, Any]:
    """
    Main entry point for scheduled sequence processing.

    Order:
    1. Scan all user inboxes first (detect responses, mark as engaged)
    2. Advance contacts to next step when next_step_at has passed

    Returns:
        {
            "inbox": {...},
            "advancements": {...}
        }
    """
    app_logger.info("Starting sequence processing run")

    inbox_stats = await _scan_all_inboxes()
    advancement_stats = await _process_pending_advancements()

    app_logger.info(
        f"Sequence processing complete: inbox={inbox_stats}, advancements={advancement_stats}"
    )

    return {"inbox": inbox_stats, "advancements": advancement_stats}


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


async def _process_pending_advancements() -> Dict[str, Any]:
    """
    Find contacts due for step advancement and advance them.

    Finds contacts where:
    - enrollment_status = 'awaiting_response'
    - next_step_at <= NOW()

    For each, calls advance_step() to create draft for next step.

    Returns:
        {
            "contacts_processed": N,
            "contacts_advanced": N,
            "contacts_exhausted": N,
            "contacts_failed": N,
        }
    """
    contacts = await contact_tracking_dao.get_contacts_ready_for_next_step()
    app_logger.info(f"Found {len(contacts)} contacts ready for step advancement")

    contacts_advanced = 0
    contacts_exhausted = 0
    contacts_failed = 0

    for contact in contacts:
        user_id = contact["user_id"]
        contact_id = contact["contact_id"]
        current_step = contact["current_step"]
        next_step = current_step + 1

        try:
            result = await contact_relationship_manager.advance_step(
                user_id=user_id,
                contact_id=contact_id,
                next_step=next_step,
            )

            # Check if exhausted (no more steps) vs advanced (new draft created)
            if result.get("enrollment_status") is None:
                contacts_exhausted += 1
                app_logger.info(f"Contact {contact_id} exhausted sequence")
            else:
                contacts_advanced += 1
                app_logger.info(f"Contact {contact_id} advanced to step {next_step}")

        except Exception as e:
            contacts_failed += 1
            app_logger.warning(
                f"Failed to advance contact {contact_id} to step {next_step}: {e}"
            )

    return {
        "contacts_processed": len(contacts),
        "contacts_advanced": contacts_advanced,
        "contacts_exhausted": contacts_exhausted,
        "contacts_failed": contacts_failed,
    }
