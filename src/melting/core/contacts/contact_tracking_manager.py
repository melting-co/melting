"""Business logic for user-contact tracking relationships"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException, ValidationException


# Valid tracking statuses
VALID_CONTACT_TRACKING_STATUSES = {
    "researching",
    "outreach_sent",
    "responded",
    "lead",
    "not_interested",
}


class ContactTrackingManager:
    """Manager for user-contact tracking relationships"""

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Track a contact for a user.

        Args:
            user_id: User ID
            contact_id: Contact ID
            status: Tracking status (researching, outreach_sent, responded, lead, not_interested)
            notes: Tracking notes
            last_contact_date: When user last contacted this person
            next_followup_date: Planned next followup date

        Returns:
            User-contact relationship dict

        Raises:
            ValidationException: If validation fails
            ResourceNotFoundException: If contact not found
        """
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

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """Stop tracking a contact."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await user_relations_dao.untrack_contact(user_id, contact_id)

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Update contact tracking status or metadata.

        Args:
            user_id: User ID
            contact_id: Contact ID
            status: New tracking status (optional)
            notes: Updated notes (optional)
            last_contact_date: Updated last contact date (optional)
            next_followup_date: Updated followup date (optional)

        Returns:
            Updated tracking dict

        Raises:
            ValidationException: If validation fails
            ResourceNotFoundException: If tracking not found
        """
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

    async def record_contact_outreach(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Record that user sent outreach to a contact."""
        return await self.update_contact_tracking(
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
        return await self.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            next_followup_date=followup_date,
            notes=notes
        )

    async def get_tracked_contacts(
        self,
        user_id: str,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get contacts user is tracking."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_user_contacts(user_id, status)

    async def get_contacts_needing_followup(self, user_id: str) -> List[Dict[str, Any]]:
        """Returns contacts where next_followup_date is in the past."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        return await user_relations_dao.get_contacts_needing_followup(user_id)


# Singleton instance
contact_tracking_manager = ContactTrackingManager()
