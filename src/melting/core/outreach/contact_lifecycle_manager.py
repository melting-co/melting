"""
Contact lifecycle manager - contact tracking and outreach status.

Manages:
- Contact tracking (track/untrack, relationship status)
- Contact outreach lifecycle (waiting_for_response → needs_reply → dead_lead)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Valid contact tracking statuses
VALID_CONTACT_STATUSES = {
    "researching",
    "waiting_for_response",
    "needs_reply",
    "dead_lead",
}

# Contact lifecycle configuration
FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Business days before needing follow-up
MAX_FOLLOWUP_ATTEMPTS = 3  # Follow-ups before marking dead_lead


class ContactLifecycleManager:
    """
    Manages contact tracking and outreach lifecycle.

    Contact Tracking:
    - track_contact: Start tracking a contact
    - untrack_contact: Stop tracking a contact
    - update_contact_tracking: Update tracking status/metadata
    - get_tracked_contacts: Get all tracked contacts

    Outreach Lifecycle (status flow):
    - User sends outreach → waiting_for_response
    - Contact replies → needs_reply
    - User replies → waiting_for_response
    - No response after MAX_FOLLOWUP_ATTEMPTS → dead_lead
    """

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: Initial status (default: researching)
            notes: Optional notes
            last_activity_date: Optional last activity date
            next_followup_date: Optional next followup date

        Returns:
            Tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """
        Stop tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            True if untracked
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await contacts_dao.untrack_contact(user_id, contact_id)

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update contact tracking status or metadata.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: New status (optional)
            notes: New notes (optional)
            last_activity_date: Last activity date (optional)
            next_followup_date: Next followup date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        tracking = await contacts_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def get_tracked_contacts(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts the user is tracking.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked contacts
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.get_user_contacts(user_id, status)

    # =========================================================================
    # STATUS UPDATES (OUTREACH LIFECYCLE)
    # =========================================================================

    async def record_outreach(
        self,
        user_id: str,
        contact_id: str,
        notes: str | None = None,
    ) -> Dict[str, Any]:
        """
        Record that user sent outreach/reply to a contact.

        Sets status to waiting_for_response and updates last_activity_date.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: Optional notes

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        tracking = await contacts_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status="waiting_for_response",
            last_activity_date=datetime.utcnow(),
            notes=notes,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        app_logger.info(
            f"Recorded outreach - user: {user_id}, contact: {contact_id}"
        )

        return tracking

    async def mark_responded(self, user_id: str, contact_id: str) -> str:
        """
        Mark contact as having responded (contact replied).

        Sets status to needs_reply, updates last_activity_date, resets followup_count.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            The new status value ("needs_reply")
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Set status to needs_reply
        await contacts_dao.update_tracking_status(
            user_id, contact_id, "needs_reply"
        )

        # Update last_activity_date to now (contact replied)
        await contacts_dao.update_last_activity_date(
            user_id, contact_id, datetime.utcnow()
        )

        # Reset followup count (fresh chances)
        await contacts_dao.reset_followup_count(user_id, contact_id)

        app_logger.info(
            f"Marked contact responded - user: {user_id}, contact: {contact_id}"
        )

        return "needs_reply"

    async def mark_dead_lead(self, user_id: str, contact_id: str) -> Dict[str, Any]:
        """
        Mark contact as dead_lead.

        Called when contact has received MAX_FOLLOWUP_ATTEMPTS with no response.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        result = await contacts_dao.update_tracking_status(
            user_id, contact_id, "dead_lead"
        )

        if not result:
            raise ResourceNotFoundException("Contact tracking not found")

        app_logger.info(
            f"Marked dead lead - user: {user_id}, contact: {contact_id}"
        )

        return result

    # =========================================================================
    # QUERIES
    # =========================================================================

    async def get_contacts_to_monitor(
        self, user_id: str
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get contacts that should be monitored for responses.

        Returns contacts in two categories:
        - waiting: status = "waiting_for_response" (user sent, waiting for contact)
        - needs_reply: status = "needs_reply" (contact replied, user should respond)

        Args:
            user_id: User UUID

        Returns:
            {"waiting": [...], "needs_reply": [...]}
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        waiting_contacts = await contacts_dao.get_tracked_contacts_by_statuses(
            user_id, ["waiting_for_response"]
        )
        needs_reply_contacts = await contacts_dao.get_tracked_contacts_by_statuses(
            user_id, ["needs_reply"]
        )

        return {"waiting": waiting_contacts, "needs_reply": needs_reply_contacts}

    async def get_contacts_needing_followup(
        self, user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get contacts where business days since last activity >= threshold.

        Only checks contacts in waiting_for_response status.

        Args:
            user_id: User UUID

        Returns:
            List of contacts needing follow-up with days_since_activity added
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.utils.datetime_utils import calculate_business_days_since

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Only check waiting_for_response contacts
        contacts = await contacts_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        need_followup = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            if not last_activity:
                continue

            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                continue

            days_since = calculate_business_days_since(last_activity)

            if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                contact["days_since_activity"] = days_since
                need_followup.append(contact)

        return need_followup

    async def get_contacts_for_dead_lead(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get contacts that should be marked as dead_lead.

        Filters waiting_for_response contacts where:
        - followup_count >= MAX_FOLLOWUP_ATTEMPTS
        - business days since last activity >= threshold

        Args:
            user_id: User UUID

        Returns:
            List of contacts to mark as dead_lead
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.utils.datetime_utils import calculate_business_days_since

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        contacts = await contacts_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        dead_leads = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            if not last_activity:
                continue

            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                days_since = calculate_business_days_since(last_activity)
                if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                    contact["days_since_activity"] = days_since
                    dead_leads.append(contact)

        return dead_leads

    # =========================================================================
    # REPORTS
    # =========================================================================

    async def get_outreach_reports(
        self, user_id: str, days: int = 7
    ) -> List[Dict[str, Any]]:
        """
        Get recent daily outreach reports for a user.

        Returns the last N days of daily outreach reports.
        Each report contains respondents, contacts needing follow-up, and dead leads.

        Args:
            user_id: User UUID
            days: Number of days to look back (default: 7)

        Returns:
            List of daily outreach report notifications
        """
        from melting.core.dao.notifications_dao import notifications_dao

        return await notifications_dao.get_recent_by_type(
            user_id=user_id,
            notification_type="daily_outreach_report",
            days=days
        )


# Singleton instance
contact_lifecycle_manager = ContactLifecycleManager()


def get_contact_lifecycle_manager() -> ContactLifecycleManager:
    """Get the contact lifecycle manager singleton."""
    return contact_lifecycle_manager
