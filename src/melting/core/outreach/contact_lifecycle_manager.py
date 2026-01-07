"""
Contact lifecycle manager - basic contact tracking.

Note: Workflow state (outreach status, follow-ups, responses) is now tracked
via sequence_enrollments, not here. This manager handles:
- Contact tracking (track/untrack)
- Recording when contacts respond (last_response_at)
- Basic metadata (notes, last_activity_date)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger


class ContactLifecycleManager:
    """
    Manages contact tracking relationships.

    Contact workflow (outreach, responses, follow-ups) is handled by
    sequence_enrollments. This manager provides:
    - track_contact: Start tracking a contact
    - untrack_contact: Stop tracking a contact
    - update_contact_tracking: Update notes/metadata
    - get_tracked_contacts: Get all tracked contacts
    - set_last_response_at: Record when contact responded
    """

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: Optional notes
            last_activity_date: Optional last activity date

        Returns:
            Tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        return await contacts_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
            last_activity_date=last_activity_date,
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
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update contact tracking metadata.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: New notes (optional)
            last_activity_date: Last activity date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        tracking = await contacts_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
            last_activity_date=last_activity_date,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def get_tracked_contacts(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all contacts the user is tracking.

        Args:
            user_id: User UUID

        Returns:
            List of tracked contacts
        """
        from melting.core.dao.contacts_dao import contacts_dao

        return await contacts_dao.get_user_contacts(user_id)

    # =========================================================================
    # RESPONSE TRACKING
    # =========================================================================

    async def set_last_response_at(
        self,
        user_id: str,
        contact_id: str,
        response_at: Optional[datetime] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Record when a contact responded.

        Called by inbox monitoring when a response is detected.
        Also updates last_activity_date to the same timestamp.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            response_at: When the response was received (defaults to now)

        Returns:
            Updated tracking record or None if not tracked
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if response_at is None:
            response_at = datetime.utcnow()

        result = await contacts_dao.set_last_response_at(
            user_id, contact_id, response_at
        )

        if result:
            app_logger.info(
                f"Recorded contact response - user: {user_id}, contact: {contact_id}"
            )

        return result


# Singleton instance
contact_lifecycle_manager = ContactLifecycleManager()


def get_contact_lifecycle_manager() -> ContactLifecycleManager:
    """Get the contact lifecycle manager singleton."""
    return contact_lifecycle_manager
