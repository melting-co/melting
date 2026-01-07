"""Notifications for sequences (badge counts).

This module provides notification counts for the UI, such as
pending drafts that need review.

Note: Daily digest emails are not implemented yet. When added,
they will use sequences_dao.get_users_with_pending_drafts().
"""

from collections import Counter
from typing import Any, Dict, List

from melting.core.dao.sequences_dao import sequences_dao


class SequenceNotificationsManager:
    """Manages sequence notification counts for UI badges."""

    async def get_notification_counts(self, user_id: str) -> Dict[str, int]:
        """
        Get notification counts for UI badges.

        Returns:
            Counts for pending drafts, needs reply, etc.
        """
        pending_drafts = await sequences_dao.count_pending_drafts_for_user(user_id)

        return {
            "pending_drafts": pending_drafts,
            "needs_reply": 0,  # TODO: Add needs_reply count from user_contacts
        }

    async def get_notification_counts_by_company(
        self, user_id: str
    ) -> Dict[str, Dict[str, int]]:
        """
        Get notification counts grouped by company_id.

        Returns:
            Dict mapping company_id to counts: {
                "company-uuid": {"pending_drafts": 5, "needs_reply": 0, "total": 5},
                ...
            }
        """
        drafts = await sequences_dao.get_pending_drafts_for_user(user_id)

        # Group counts by company using Counter
        by_company = Counter(str(draft["company_id"]) for draft in drafts)

        # Format response
        return {
            company_id: {
                "pending_drafts": count,
                "needs_reply": 0,  # TODO: Add needs_reply count
                "total": count,
            }
            for company_id, count in by_company.items()
        }

    async def get_pending_drafts_summary(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get summary of pending drafts grouped by company.

        Used for displaying pending drafts in the UI.
        """
        drafts = await sequences_dao.get_pending_drafts_for_user(user_id)

        # Group by company
        by_company: Dict[str, List[Dict[str, Any]]] = {}
        for draft in drafts:
            company_id = str(draft["company_id"])
            if company_id not in by_company:
                by_company[company_id] = []
            by_company[company_id].append({
                "enrollment_id": str(draft["id"]),
                "contact_name": f"{draft['contact_first_name']} {draft['contact_last_name']}",
                "contact_email": draft["contact_email"],
                "sequence_name": draft["sequence_name"],
                "draft_generated_at": draft["draft_generated_at"],
            })

        return [
            {"company_id": cid, "drafts": d}
            for cid, d in by_company.items()
        ]


# Singleton
sequence_notifications_manager = SequenceNotificationsManager()
