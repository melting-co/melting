"""
ContactTrackingManager - V2

Manages user's relationships with contacts: tracking, temperature, and activities.

Outreach operations (enrollment, messaging, inbox scanning, conversations)
are handled by OutreachManager.
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contact_tracking_dao import (
    CONTACT_TEMPERATURES,
    contact_tracking_dao,
)
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.contacts import (
    ContactActivityResponse,
    ContactTrackingResponse,
    TrackedContactListItem,
    TrackedContactsResponse,
    TrackedContactWithDetails,
)
from melting.core.task_manager import task_manager
from melting.infra.logging import app_logger


class ContactTrackingManager:
    """
    Business logic for user-contact relationships.

    Handles:
    - Contact tracking (track, untrack, update, get)
    - Relationship metadata (notes, tags, starred, how_we_met)
    - Temperature management (cold/warm/hot)
    - Response handling (mark_responded)
    - Activity logging
    """

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
    ) -> ContactTrackingResponse:
        """Track a contact for outreach."""
        contact = await companies_dao.get_contact(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        tracking = await contact_tracking_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
        )

        app_logger.info(f"Contact tracked: {contact_id} by user {user_id}")

        return ContactTrackingResponse.from_tracking(tracking)

    async def untrack_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> bool:
        """Stop tracking a contact. Cleans up enrollment and pending drafts first."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            return False

        if tracking.is_enrolled:
            from melting.core.outreach_manager import outreach_manager

            await outreach_manager.unenroll_contact(user_id, contact_id)

        result = await contact_tracking_dao.untrack_contact(user_id, contact_id)

        if result:
            app_logger.info(f"Contact untracked: {contact_id} by user {user_id}")
            # Task hook: delete all tasks for this contact
            try:
                await task_manager.delete_tasks_by_entity(user_id=user_id, contact_id=contact_id)
            except Exception as e:
                app_logger.error(f"Task hook failed (untrack_contact): {e}")

        return result

    async def update_tracking(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_starred: Optional[bool] = None,
        how_we_met: Optional[str] = None,
        can_refer_me: Optional[bool] = None,
    ) -> ContactTrackingResponse:
        """Update contact tracking relationship fields."""
        tracking = await contact_tracking_dao.update_tracking(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
            tags=tags,
            is_starred=is_starred,
            how_we_met=how_we_met,
            can_refer_me=can_refer_me,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        return ContactTrackingResponse.from_tracking(tracking)

    async def get_tracked_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> TrackedContactWithDetails:
        """Get tracking record for a contact with full contact details."""
        result = await contact_tracking_dao.get_tracked_contact_with_details(
            user_id, contact_id
        )

        if not result:
            raise ResourceNotFoundException("Contact not tracked")

        return TrackedContactWithDetails.from_row(result)

    async def get_tracked_contacts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        temperature: Optional[str] = None,
        is_enrolled: Optional[bool] = None,
        is_starred: Optional[bool] = None,
        limit: int = 100,
    ) -> TrackedContactsResponse:
        rows = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            company_id=company_id,
            temperature=temperature,
            is_enrolled=is_enrolled,
            is_starred=is_starred,
            limit=limit,
        )
        contacts = [TrackedContactListItem.from_row(row) for row in rows]
        temperature_counts = await contact_tracking_dao.get_temperature_counts(user_id)

        return TrackedContactsResponse(
            contacts=contacts,
            total_count=len(contacts),
            temperature_counts=temperature_counts,
        )

    async def set_temperature(
        self,
        user_id: str,
        contact_id: str,
        temperature: str,
    ) -> ContactTrackingResponse:
        """Set contact relationship temperature (cold/warm/hot)."""
        if temperature not in CONTACT_TEMPERATURES:
            raise ValidationException(
                f"Invalid temperature '{temperature}'. Valid: {', '.join(CONTACT_TEMPERATURES)}"
            )

        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        updated = await contact_tracking_dao.update_temperature(user_id, contact_id, temperature)

        app_logger.info(f"Contact temperature updated: {contact_id} -> {temperature}")

        return ContactTrackingResponse.from_tracking(updated)

    async def mark_responded(
        self,
        user_id: str,
        contact_id: str,
        temperature: str = "warm",
    ) -> ContactTrackingResponse:
        """
        Mark contact as having responded.

        Effects:
        1. Update last_response_at
        2. Set temperature (defaults to 'warm')
        3. Clear enrollment (exit sequence)

        Used when a contact replies to any email (sequence or one-off).
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        await contact_tracking_dao.update_response_timestamp(user_id, contact_id)
        await contact_tracking_dao.update_temperature(user_id, contact_id, temperature)

        if tracking.is_enrolled:
            if tracking.draft_message_id:
                from melting.core.dao.outreach_messages_dao import outreach_messages_dao

                await outreach_messages_dao.delete(tracking.draft_message_id, user_id)

            updated = await contact_tracking_dao.clear_enrollment(
                user_id, contact_id, terminal_status="responded"
            )
        else:
            updated = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)

        app_logger.info(f"Contact marked as responded: {contact_id}, temp={temperature}")

        # Task hook: create respond task
        try:
            contact = await companies_dao.get_contact(contact_id)
            contact_name = f"{contact.first_name} {contact.last_name}".strip() if contact else "Unknown"
            await task_manager.create_system_task(
                user_id=user_id,
                title=f"Reply to {contact_name}",
                type="respond",
                priority="high",
                company_id=contact.company_id if contact else None,
                contact_id=contact_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (mark_responded): {e}")

        return ContactTrackingResponse.from_tracking(updated)

    async def log_activity(
        self,
        user_id: str,
        contact_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ContactActivityResponse:
        """Log an activity for a contact."""
        activity = await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type=activity_type,
            title=title,
            notes=notes,
            message_id=message_id,
            metadata=metadata,
        )

        return ContactActivityResponse.from_activity(activity)

    async def get_timeline(
        self,
        user_id: str,
        contact_id: str,
        limit: int = 50,
    ) -> List[ContactActivityResponse]:
        activities = await contact_tracking_dao.get_activities(
            user_id=user_id,
            contact_id=contact_id,
            limit=limit,
        )
        return [ContactActivityResponse.from_activity(a) for a in activities]

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[ContactActivityResponse]:
        """Get recent activities across all tracked contacts."""
        activities = await contact_tracking_dao.get_recent_activities(
            user_id=user_id,
            limit=limit,
        )
        return [ContactActivityResponse.from_row(a) for a in activities]


contact_tracking_manager = ContactTrackingManager()
