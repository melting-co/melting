"""Contact pipeline - user-contact tracking relationships and outreach status"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.utils.datetime_utils import calculate_business_days_since

# Valid tracking statuses
VALID_CONTACT_TRACKING_STATUSES = {
    "researching",
    "outreach_sent",
    "responded",
    "lead",
    "not_interested",
    "dead_lead",
}

# Configuration for inbox monitoring
FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Business days before needing follow-up
MAX_FOLLOWUP_ATTEMPTS = 3  # Follow-ups before marking dead_lead


class ContactPipeline:
    """Manages user-contact tracking relationships."""

    async def track(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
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
            last_contact_date=last_contact_date,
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
        last_contact_date: Optional[datetime] = None,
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
            last_contact_date=last_contact_date,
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
        """Record that user sent outreach to a contact."""
        return await self.update_status(
            user_id=user_id,
            contact_id=contact_id,
            status="outreach_sent",
            last_contact_date=datetime.utcnow(),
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
        - COLD: status = "outreach_sent" (awaiting first response)
        - WARM: status = "responded" or "lead" (ongoing conversation)

        Args:
            user_id: User UUID

        Returns:
            {"cold": [...], "warm": [...]}
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        cold_contacts = await user_relations_dao.get_tracked_contacts_by_statuses(
            user_id, ["outreach_sent"]
        )
        warm_contacts = await user_relations_dao.get_tracked_contacts_by_statuses(
            user_id, ["responded", "lead"]
        )

        return {
            "cold": cold_contacts,
            "warm": warm_contacts
        }

    async def mark_responded(
        self,
        user_id: str,
        contact_id: str,
        previous_status: str
    ) -> str:
        """
        Mark contact as responded and reset followup_count.

        - If previous_status was "outreach_sent" -> change to "responded"
        - If previous_status was "responded" or "lead" -> no status change
        - ALWAYS reset followup_count = 0 (fresh "3 strikes")

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            previous_status: The contact's status before responding

        Returns:
            The new status value
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Determine new status
        new_status = previous_status
        if previous_status == "outreach_sent":
            new_status = "responded"
            await user_relations_dao.update_tracking_status(user_id, contact_id, new_status)

        # Always reset followup count when contact responds
        await user_relations_dao.reset_followup_count(user_id, contact_id)

        return new_status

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
        Get contacts where business days since last contact >= threshold.

        Filters contacts where:
        - status in ("outreach_sent", "responded", "lead")
        - last_contact_date + FOLLOWUP_THRESHOLD_BUSINESS_DAYS <= today
        - followup_count < MAX_FOLLOWUP_ATTEMPTS

        Args:
            user_id: User UUID

        Returns:
            List of contacts needing follow-up with days_since_contact added
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Get all contacts in outreach statuses
        contacts = await user_relations_dao.get_contacts_with_tracking_info(
            user_id, ["outreach_sent", "responded", "lead"]
        )

        need_followup = []
        for contact in contacts:
            last_contact = contact.get("last_contact_date")
            followup_count = contact["followup_count"]

            # Skip if no last_contact_date
            if not last_contact:
                continue

            # Skip if already at max follow-ups
            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                continue

            # Calculate business days since last contact
            days_since = calculate_business_days_since(last_contact)

            # Check if threshold exceeded
            if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                contact["days_since_contact"] = days_since
                need_followup.append(contact)

        return need_followup

    async def get_contacts_for_dead_lead(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get contacts that should be marked as dead_lead.

        Filters contacts where:
        - status in ("outreach_sent", "responded", "lead")
        - followup_count >= MAX_FOLLOWUP_ATTEMPTS
        - business days since last contact >= threshold (still no response)

        Args:
            user_id: User UUID

        Returns:
            List of contacts to mark as dead_lead
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Get all contacts in outreach statuses
        contacts = await user_relations_dao.get_contacts_with_tracking_info(
            user_id, ["outreach_sent", "responded", "lead"]
        )

        dead_leads = []
        for contact in contacts:
            last_contact = contact.get("last_contact_date")
            followup_count = contact["followup_count"]

            # Skip if no last_contact_date
            if not last_contact:
                continue

            # Check if at max follow-ups
            if followup_count >= MAX_FOLLOWUP_ATTEMPTS:
                # Verify threshold time has passed (they had time to respond)
                days_since = calculate_business_days_since(last_contact)
                if days_since >= FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                    contact["days_since_contact"] = days_since
                    dead_leads.append(contact)

        return dead_leads


# Singleton instance
contact_pipeline = ContactPipeline()


def get_contact_pipeline() -> ContactPipeline:
    """Get the contact pipeline singleton"""
    return contact_pipeline
