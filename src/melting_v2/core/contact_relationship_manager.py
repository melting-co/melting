"""
ContactRelationshipManager - V2

Manages user's relationships with contacts - tracking, notes, sequences, and outreach.

V2 Design:
- Contact relationship separate from entity (contact_tracking_dao tracks user relationships)
- Unified enrollment state on contact_tracking record
- Draft approval flow: enroll → draft_pending → approve → awaiting_response
- Step advancement: after threshold passes, advance to next step
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.dao.contact_tracking_dao import (
    CONTACT_STATUSES,
    contact_tracking_dao,
)
from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao
from melting_v2.core.email_operations import (
    record_inbound_message,
    save_draft,
    scan_inbox_for_responses,
    send_email,
)
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.infra.logging import app_logger


class ContactRelationshipManager:
    """
    Business logic for user-contact relationships and outreach.

    Handles:
    - Contact tracking (track, untrack, update, get)
    - Relationship metadata (notes, tags, starred, how_we_met)
    - Sequence management (create, update, delete)
    - Enrollment workflow (enroll → draft → approve → send)
    - Step advancement (threshold-based progression)
    - Activity logging
    """

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Track a contact for outreach.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: Optional notes about the contact

        Returns:
            Contact tracking dict

        Raises:
            ResourceNotFoundException: Contact does not exist
        """
        # Verify contact exists
        contact = await companies_dao.get_contact(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        tracking = await contact_tracking_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
        )

        app_logger.info(f"Contact tracked: {contact_id} by user {user_id}")

        return self._tracking_to_dict(tracking)

    async def untrack_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> bool:
        """
        Stop tracking a contact.

        Returns:
            True if untracked, False if wasn't tracked
        """
        result = await contact_tracking_dao.untrack_contact(user_id, contact_id)

        if result:
            app_logger.info(f"Contact untracked: {contact_id} by user {user_id}")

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
    ) -> Dict[str, Any]:
        """
        Update contact tracking relationship fields.

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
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

        return self._tracking_to_dict(tracking)

    async def get_tracked_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """
        Get tracking record for a contact.

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)

        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        return self._tracking_to_dict(tracking)

    async def get_tracked_contacts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        status: Optional[str] = None,
        is_enrolled: Optional[bool] = None,
        is_starred: Optional[bool] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked contacts with optional filters.

        Returns list with contact details included.
        """
        contacts = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            company_id=company_id,
            status=status,
            is_enrolled=is_enrolled,
            is_starred=is_starred,
            limit=limit,
        )

        return contacts

    # =========================================================================
    # SEQUENCE MANAGEMENT
    # =========================================================================

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        steps: List[Dict[str, Any]],
        status: str = "draft",
    ) -> Dict[str, Any]:
        """
        Create an outreach sequence.

        Args:
            user_id: User UUID
            company_id: Company UUID (one sequence per user+company)
            name: Sequence name
            steps: List of step configs [{step_number, delay_days, template_id, description}]
            status: draft/active/paused

        Raises:
            ValidationException: Missing name or empty steps
        """
        if not name or not name.strip():
            raise ValidationException("Sequence name is required")

        if not steps:
            raise ValidationException("Sequence must have at least one step")

        sequence = await contact_tracking_dao.create_sequence(
            user_id=user_id,
            company_id=company_id,
            name=name.strip(),
            steps=steps,
            status=status,
        )

        app_logger.info(f"Sequence created: {sequence.id} for company {company_id}")

        return self._sequence_to_dict(sequence)

    async def get_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get sequence for a user+company.

        Returns:
            Sequence dict or None if not found
        """
        sequence = await contact_tracking_dao.get_sequence(user_id, company_id)

        if not sequence:
            return None

        return self._sequence_to_dict(sequence)

    async def update_sequence(
        self,
        sequence_id: str,
        user_id: str,
        name: Optional[str] = None,
        steps: Optional[List[Dict[str, Any]]] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update sequence fields.

        Raises:
            ResourceNotFoundException: Sequence not found
        """
        sequence = await contact_tracking_dao.update_sequence(
            sequence_id=sequence_id,
            name=name,
            steps=steps,
            status=status,
        )

        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        app_logger.info(f"Sequence updated: {sequence_id}")

        return self._sequence_to_dict(sequence)

    async def delete_sequence(
        self,
        sequence_id: str,
        user_id: str,
    ) -> bool:
        """
        Delete a sequence.

        Returns:
            True if deleted, False if not found
        """
        result = await contact_tracking_dao.delete_sequence(sequence_id)

        if result:
            app_logger.info(f"Sequence deleted: {sequence_id}")

        return result

    # =========================================================================
    # ENROLLMENT WORKFLOW
    # =========================================================================

    async def enroll_contact(
        self,
        user_id: str,
        contact_id: str,
        sequence_id: str,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Enroll contact in a sequence.

        Creates initial draft and sets status to draft_pending.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            sequence_id: Sequence UUID
            subject: Email subject (can contain {{variables}})
            body: Email body
            template_id: Optional template used

        Raises:
            ResourceNotFoundException: Contact not tracked or sequence not found
        """
        # Verify contact is tracked
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Verify sequence exists
        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id)
        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        # Create draft message
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        # Enroll in sequence
        updated = await contact_tracking_dao.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
            draft_message_id=draft["id"],
            original_subject=subject,
        )

        app_logger.info(f"Contact enrolled: {contact_id} in sequence {sequence_id}")

        return self._tracking_to_dict(updated)

    async def unenroll_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """
        Unenroll contact from sequence.

        Sets status to 'contacted' and clears sequence fields.

        Raises:
            ValidationException: Contact not enrolled
        """
        # Check if enrolled
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        updated = await contact_tracking_dao.unenroll_contact(user_id, contact_id)

        app_logger.info(f"Contact unenrolled: {contact_id}")

        return self._tracking_to_dict(updated)

    async def approve_draft(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """
        Approve pending draft and send email.

        Sends the draft email and sets status to awaiting_response.

        Raises:
            ValidationException: No pending draft
        """
        # Get tracking record
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.status != "draft_pending":
            raise ValidationException("No pending draft for this contact")

        if not tracking.draft_message_id:
            raise ValidationException("Draft message not found")

        # Get sequence to calculate next step time
        sequence = await contact_tracking_dao.get_sequence_by_id(tracking.sequence_id)
        current_step = tracking.current_step

        # Calculate next_step_at based on sequence step delay
        next_step_at = None
        if sequence and current_step < len(sequence.steps):
            next_step_config = sequence.steps[current_step]  # 0-indexed, current_step is 1-indexed
            delay_days = next_step_config["delay_days"]
            next_step_at = datetime.now(timezone.utc) + timedelta(days=delay_days)

        # Send email
        await send_email(
            user_id=user_id,
            draft_id=tracking.draft_message_id,
            sequence_id=tracking.sequence_id,
            sequence_step=current_step,
        )

        # Mark as sent
        updated = await contact_tracking_dao.mark_sent(
            user_id=user_id,
            contact_id=contact_id,
            next_step_at=next_step_at or datetime.now(timezone.utc) + timedelta(days=3),
        )

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_sent",
            title=f"Step {current_step} email sent",
            message_id=tracking.draft_message_id,
        )

        app_logger.info(f"Draft approved and sent: {contact_id} step {current_step}")

        return self._tracking_to_dict(updated)

    async def get_pending_drafts(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts with pending drafts for approval.
        """
        return await contact_tracking_dao.get_pending_drafts(user_id)

    async def get_enrolled_contacts(
        self,
        sequence_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts enrolled in a sequence.
        """
        return await contact_tracking_dao.get_enrolled_contacts(sequence_id)

    # =========================================================================
    # STEP ADVANCEMENT
    # =========================================================================

    async def advance_step(
        self,
        user_id: str,
        contact_id: str,
        next_step: int,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Advance contact to next sequence step.

        If next_step exceeds sequence length, marks as exhausted.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            next_step: Step number to advance to
            subject: Email subject for next step
            body: Email body
            template_id: Optional template used

        Returns:
            Updated tracking dict
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Get sequence to check total steps
        sequence = await contact_tracking_dao.get_sequence_by_id(tracking.sequence_id)
        if not sequence:
            raise ValidationException("Contact not enrolled in a sequence")

        total_steps = len(sequence.steps)

        # If we've exceeded the sequence, mark as exhausted
        if next_step > total_steps:
            updated = await contact_tracking_dao.mark_exhausted(user_id, contact_id)
            app_logger.info(f"Sequence exhausted for contact: {contact_id}")
            return self._tracking_to_dict(updated)

        # Create draft for next step
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        # Advance to next step
        updated = await contact_tracking_dao.advance_step(
            user_id=user_id,
            contact_id=contact_id,
            new_step=next_step,
            draft_message_id=draft["id"],
        )

        app_logger.info(f"Advanced to step {next_step} for contact: {contact_id}")

        return self._tracking_to_dict(updated)

    # =========================================================================
    # STATUS UPDATES
    # =========================================================================

    async def update_status(
        self,
        user_id: str,
        contact_id: str,
        status: str,
    ) -> Dict[str, Any]:
        """
        Update contact status.

        Valid statuses: identified, draft_pending, awaiting_response, paused,
                       contacted, engaged, exhausted, converted, bounced

        Raises:
            ValidationException: Invalid status
            ResourceNotFoundException: Contact not tracked
        """
        if status not in CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status '{status}'. Valid: {', '.join(CONTACT_STATUSES)}"
            )

        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        updated = await contact_tracking_dao.update_status(user_id, contact_id, status)

        app_logger.info(f"Contact status updated: {contact_id} -> {status}")

        return self._tracking_to_dict(updated)

    # =========================================================================
    # ACTIVITY LOGGING
    # =========================================================================

    async def log_activity(
        self,
        user_id: str,
        contact_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Log an activity for a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            activity_type: email_sent, email_opened, email_replied, meeting, note, etc.
            title: Activity title
            notes: Optional notes
            message_id: Optional linked message ID
            metadata: Optional additional data

        Returns:
            Activity dict
        """
        activity = await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type=activity_type,
            title=title,
            notes=notes,
            message_id=message_id,
            metadata=metadata,
        )

        return self._activity_to_dict(activity)

    async def get_activities(
        self,
        user_id: str,
        contact_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get activity timeline for a contact.
        """
        activities = await contact_tracking_dao.get_activities(
            user_id=user_id,
            contact_id=contact_id,
            limit=limit,
        )

        return [self._activity_to_dict(a) for a in activities]

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        Get recent activities across all contacts.
        """
        return await contact_tracking_dao.get_recent_activities(
            user_id=user_id,
            limit=limit,
        )

    # =========================================================================
    # INBOX MONITORING
    # =========================================================================

    async def process_inbox_responses(self, user_id: str) -> Dict[str, Any]:
        """
        Scan user's inbox for responses and process them.

        This is the main entry point for inbox monitoring. It:
        1. Gets enrolled contacts for the user
        2. Finds sent messages with thread IDs
        3. Scans Gmail inbox for responses in those threads
        4. For each response: records message, updates status to engaged, logs activity

        Args:
            user_id: User UUID

        Returns:
            {
                "responses_detected": N,
                "contacts_processed": [contact_id, ...],
            }

        Raises:
            ValidationException: Gmail not connected
        """
        # Get enrolled contacts (active in sequences)
        enrolled_contacts = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            is_enrolled=True,
            limit=500,
        )

        if not enrolled_contacts:
            app_logger.info(f"User {user_id}: no enrolled contacts to monitor")
            return {"responses_detected": 0, "contacts_processed": []}

        # Extract contact IDs
        contact_ids = [c["contact_id"] for c in enrolled_contacts]

        # Get sent messages with thread IDs for these contacts
        sent_messages = await outreach_messages_dao.get_sent_messages_with_thread_ids(
            user_id=user_id,
            contact_ids=contact_ids,
        )

        if not sent_messages:
            app_logger.info(f"User {user_id}: no sent messages with thread IDs")
            return {"responses_detected": 0, "contacts_processed": []}

        # Build thread_id -> contact info lookup
        thread_lookup: Dict[str, Dict[str, Any]] = {}
        for msg in sent_messages:
            thread_id = msg["gmail_thread_id"]
            if thread_id and thread_id not in thread_lookup:
                thread_lookup[thread_id] = {
                    "contact_id": msg["contact_id"],
                    "company_id": msg["company_id"],
                    "first_name": msg["first_name"],
                    "last_name": msg["last_name"],
                    "company_name": msg["company_name"],
                }

        # Scan inbox for responses
        responses = await scan_inbox_for_responses(
            user_id=user_id,
            thread_lookup=thread_lookup,
        )

        # Process each response
        contacts_processed = []
        for response in responses:
            await self._handle_contact_response(user_id, response, thread_lookup)
            contacts_processed.append(response["contact_id"])

        app_logger.info(
            f"User {user_id}: inbox scan complete, "
            f"{len(responses)} responses detected"
        )

        return {
            "responses_detected": len(responses),
            "contacts_processed": contacts_processed,
        }

    async def _handle_contact_response(
        self,
        user_id: str,
        response: Dict[str, Any],
        thread_lookup: Dict[str, Dict[str, Any]],
    ) -> None:
        """
        Handle a single contact response.

        Records the inbound message, updates contact status to engaged,
        and logs an activity.
        """
        contact_id = response["contact_id"]
        contact_info = thread_lookup[response["gmail_thread_id"]]

        # Record the inbound message
        message = await record_inbound_message(
            user_id=user_id,
            contact_id=contact_id,
            gmail_message_id=response["gmail_message_id"],
            gmail_thread_id=response["gmail_thread_id"],
            from_email=response["from_email"],
            subject=response["subject"],
            body=response["body"],
        )

        # If message was already recorded (duplicate), skip status update
        if message is None:
            return

        # Update contact status to engaged
        await contact_tracking_dao.update_status(
            user_id=user_id,
            contact_id=contact_id,
            status="engaged",
        )

        # Log activity
        contact_name = f"{contact_info['first_name']} {contact_info['last_name']}".strip()
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_replied",
            title=f"Response received from {contact_name}",
            message_id=message["id"],
            metadata={"from_email": response["from_email"]},
        )

        app_logger.info(
            f"Contact {contact_id} responded, status updated to engaged"
        )

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _tracking_to_dict(self, tracking) -> Dict[str, Any]:
        """Convert tracking model to dict."""
        return {
            "user_id": tracking.user_id,
            "contact_id": tracking.contact_id,
            "status": tracking.status,
            "is_enrolled": tracking.is_enrolled,
            "notes": tracking.notes,
            "tags": tracking.tags,
            "is_starred": tracking.is_starred,
            "how_we_met": tracking.how_we_met,
            "can_refer_me": tracking.can_refer_me,
            "sequence_id": tracking.sequence_id,
            "current_step": tracking.current_step,
            "draft_message_id": tracking.draft_message_id,
            "original_subject": tracking.original_subject,
            "last_sent_at": tracking.last_sent_at,
            "next_step_at": tracking.next_step_at,
            "error_message": tracking.error_message,
            "error_count": tracking.error_count,
            "created_at": tracking.created_at,
            "updated_at": tracking.updated_at,
        }

    def _sequence_to_dict(self, sequence) -> Dict[str, Any]:
        """Convert sequence model to dict."""
        return {
            "id": sequence.id,
            "user_id": sequence.user_id,
            "company_id": sequence.company_id,
            "name": sequence.name,
            "status": sequence.status,
            "steps": sequence.steps,
            "created_at": sequence.created_at,
            "updated_at": sequence.updated_at,
        }

    def _activity_to_dict(self, activity) -> Dict[str, Any]:
        """Convert activity model to dict."""
        return {
            "id": activity.id,
            "user_id": activity.user_id,
            "contact_id": activity.contact_id,
            "message_id": activity.message_id,
            "activity_type": activity.activity_type,
            "title": activity.title,
            "notes": activity.notes,
            "metadata": activity.metadata,
            "occurred_at": activity.occurred_at,
            "created_at": activity.created_at,
        }


# Singleton instance
contact_relationship_manager = ContactRelationshipManager()
