"""Contact pipeline - user-contact tracking relationships and outreach status

Simplified 4-state model:
- researching: Pre-outreach, user hasn't contacted yet
- waiting_for_response: User sent, waiting for contact to reply
- needs_reply: Contact replied, user should respond
- dead_lead: Max follow-ups reached with no response
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.utils.datetime_utils import calculate_business_days_since

# Valid tracking statuses (simplified 4-state model)
VALID_CONTACT_TRACKING_STATUSES = {
    "researching",           # Pre-outreach
    "waiting_for_response",  # User sent, waiting for contact
    "needs_reply",           # Contact replied, user should respond
    "dead_lead",             # Max follow-ups, no response
}

# Configuration for inbox monitoring
FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Business days before needing follow-up/reply reminder
MAX_FOLLOWUP_ATTEMPTS = 3  # Follow-ups before marking dead_lead


class ContactPipeline:
    """Manages user-contact tracking relationships."""

    async def track(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_activity_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Start tracking a contact for a user."""
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if status not in VALID_CONTACT_TRACKING_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_TRACKING_STATUSES))}"
            )

        return await user_relations_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date
        )

    async def untrack(self, user_id: str, contact_id: str) -> bool:
        """Stop tracking a contact."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await user_relations_dao.untrack_contact(user_id, contact_id)

    async def update_status(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_activity_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Update contact tracking status or metadata."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if status and status not in VALID_CONTACT_TRACKING_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_TRACKING_STATUSES))}"
            )

        tracking = await user_relations_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def record_outreach(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Record that user sent outreach/reply to a contact.

        Always sets status to waiting_for_response and updates last_activity_date.

        Status transitions:
        - researching -> waiting_for_response (first outreach)
        - waiting_for_response -> waiting_for_response (follow-up)
        - needs_reply -> waiting_for_response (user replied to contact's message)
        """
        return await self.update_status(
            user_id=user_id,
            contact_id=contact_id,
            status="waiting_for_response",
            last_activity_date=datetime.utcnow(),
            notes=notes
        )

    async def schedule_followup(
        self,
        user_id: str,
        contact_id: str,
        followup_date: datetime,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Schedule next followup with a contact."""
        return await self.update_status(
            user_id=user_id,
            contact_id=contact_id,
            next_followup_date=followup_date,
            notes=notes
        )

    async def get_tracked(
        self,
        user_id: str,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get contacts user is tracking."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_contacts(user_id, status)

    async def get_needing_followup(self, user_id: str) -> List[Dict[str, Any]]:
        """Get contacts where next_followup_date is in the past."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_contacts_needing_followup(user_id)

    # ============================================
    # INBOX MONITORING METHODS
    # ============================================

    async def get_contacts_to_monitor(self, user_id: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get all contacts that should be monitored for responses.

        Returns contacts in two categories:
        - waiting: status = "waiting_for_response" (user sent, waiting for contact)
        - needs_reply: status = "needs_reply" (contact replied, user should respond)

        Args:
            user_id: User UUID

        Returns:
            {"waiting": [...], "needs_reply": [...]}
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        waiting_contacts = await user_relations_dao.get_tracked_contacts_by_statuses(
            user_id, ["waiting_for_response"]
        )
        needs_reply_contacts = await user_relations_dao.get_tracked_contacts_by_statuses(
            user_id, ["needs_reply"]
        )

        return {
            "waiting": waiting_contacts,
            "needs_reply": needs_reply_contacts
        }

    async def mark_responded(
        self,
        user_id: str,
        contact_id: str
    ) -> str:
        """
        Mark contact as having responded (contact replied).

        Always sets status to needs_reply, updates last_activity_date,
        and resets followup_count to 0.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            The new status value ("needs_reply")
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Set status to needs_reply
        await user_relations_dao.update_tracking_status(user_id, contact_id, "needs_reply")

        # Update last_activity_date to now (contact replied)
        await user_relations_dao.update_last_activity_date(user_id, contact_id, datetime.utcnow())

        # Reset followup count (fresh chances)
        await user_relations_dao.reset_followup_count(user_id, contact_id)

        return "needs_reply"

    async def mark_dead_lead(self, user_id: str, contact_id: str) -> Dict[str, Any]:
        """
        Mark contact as dead_lead.

        Called when a contact has received MAX_FOLLOWUP_ATTEMPTS follow-ups
        without responding.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated tracking record
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        result = await user_relations_dao.update_tracking_status(
            user_id, contact_id, "dead_lead"
        )

        if not result:
            raise ResourceNotFoundException("Contact tracking not found")

        return result

    async def increment_followup_count(self, user_id: str, contact_id: str) -> int:
        """
        Increment followup count, return new count.

        Called when user sends a follow-up email to a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            The new followup count
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        result = await user_relations_dao.increment_followup_count(user_id, contact_id)

        if not result:
            raise ResourceNotFoundException("Contact tracking not found")

        return result["followup_count"]

    async def get_contacts_needing_followup_by_days(
        self,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get contacts where business days since last activity >= threshold.

        Only checks contacts in waiting_for_response status (user sent, waiting for contact).
        These are the contacts where we should follow up.

        Filters contacts where:
        - status = "waiting_for_response"
        - last_activity_date + FOLLOWUP_THRESHOLD_BUSINESS_DAYS <= today
        - followup_count < MAX_FOLLOWUP_ATTEMPTS

        Args:
            user_id: User UUID

        Returns:
            List of contacts needing follow-up with days_since_activity added
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Only check waiting_for_response contacts (user sent, waiting for contact)
        contacts = await user_relations_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        need_followup = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            # Skip if no last_activity_date
            if not last_activity:
                continue

            # Skip if already at max follow-ups
            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                continue

            # Calculate business days since last activity
            days_since = calculate_business_days_since(last_activity)

            # Check if threshold exceeded
            if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                contact["days_since_activity"] = days_since
                need_followup.append(contact)

        return need_followup

    async def get_contacts_for_dead_lead(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get contacts that should be marked as dead_lead.

        Only checks waiting_for_response contacts - if they replied (needs_reply),
        they're not a dead lead.

        Filters contacts where:
        - status = "waiting_for_response"
        - followup_count >= MAX_FOLLOWUP_ATTEMPTS
        - business days since last activity >= threshold (still no response)

        Args:
            user_id: User UUID

        Returns:
            List of contacts to mark as dead_lead
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Only check waiting_for_response - if they replied, not a dead lead
        contacts = await user_relations_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        dead_leads = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            # Skip if no last_activity_date
            if not last_activity:
                continue

            # Check if at max follow-ups
            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                # Verify threshold time has passed (they had time to respond)
                days_since = calculate_business_days_since(last_activity)
                if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                    contact["days_since_activity"] = days_since
                    dead_leads.append(contact)

        return dead_leads


# Singleton instance
contact_pipeline = ContactPipeline()


def get_contact_pipeline() -> ContactPipeline:
    """Get the contact pipeline singleton"""
    return contact_pipeline
