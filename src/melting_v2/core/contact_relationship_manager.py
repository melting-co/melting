"""
ContactRelationshipManager - V2

Manages user's relationships with contacts - tracking, notes, sequences, and outreach.

V2 Redesign - Separated Concerns:
1. Relationship state (temperature: cold/warm/hot) - How well do we know this person?
2. Enrollment state (enrollment_status: draft_pending/awaiting_response/paused/NULL) - Are they in a sequence?

Key flows:
- Track contact → set temperature manually or via response
- Enroll in sequence → draft_pending → approve → awaiting_response → advance steps
- One-off emails → send without enrollment, increment times_contacted
- Response handling → set temperature to warm, clear enrollment, log activity
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.dao.contact_tracking_dao import (
    CONTACT_TEMPERATURES,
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
        temperature: Optional[str] = None,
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
            temperature=temperature,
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

        Effects:
        1. Delete pending draft (if exists)
        2. Clear enrollment fields (sequence_id, enrollment_status, etc.)
        3. Log activity

        Does NOT change temperature - that's relationship state.

        Raises:
            ValidationException: Contact not enrolled
        """
        # Check if enrolled
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        # Delete pending draft if exists
        if tracking.draft_message_id:
            await outreach_messages_dao.delete(tracking.draft_message_id, user_id)

        # Clear enrollment fields
        updated = await contact_tracking_dao.unenroll_contact(user_id, contact_id)

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="unenrolled",
            title="Removed from sequence",
        )

        app_logger.info(f"Contact unenrolled: {contact_id}")

        return self._tracking_to_dict(updated)

    async def approve_draft(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """
        Approve pending draft and send email.

        Sends the draft email and sets enrollment_status to awaiting_response.
        Also increments times_contacted (handled by mark_sent in DAO).

        Raises:
            ValidationException: No pending draft
        """
        # Get tracking record
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.enrollment_status != "draft_pending":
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
    # TEMPERATURE & RESPONSE HANDLING
    # =========================================================================

    async def set_temperature(
        self,
        user_id: str,
        contact_id: str,
        temperature: str,
    ) -> Dict[str, Any]:
        """
        Set contact relationship temperature (cold/warm/hot).

        Temperature is relationship state - how well do we know this person?
        This is independent of enrollment state.

        Raises:
            ValidationException: Invalid temperature
            ResourceNotFoundException: Contact not tracked
        """
        if temperature not in CONTACT_TEMPERATURES:
            raise ValidationException(
                f"Invalid temperature '{temperature}'. Valid: {', '.join(CONTACT_TEMPERATURES)}"
            )

        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        updated = await contact_tracking_dao.update_temperature(user_id, contact_id, temperature)

        app_logger.info(f"Contact temperature updated: {contact_id} -> {temperature}")

        return self._tracking_to_dict(updated)

    async def mark_responded(
        self,
        user_id: str,
        contact_id: str,
        temperature: str = "warm",
    ) -> Dict[str, Any]:
        """
        Mark contact as having responded.

        Effects:
        1. Update last_response_at
        2. Set temperature (defaults to 'warm')
        3. Clear enrollment (exit sequence)

        Used when a contact replies to any email (sequence or one-off).

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Update response timestamp
        await contact_tracking_dao.update_response_timestamp(user_id, contact_id)

        # Set temperature (response = they engaged with us)
        await contact_tracking_dao.update_temperature(user_id, contact_id, temperature)

        # Clear enrollment if enrolled (they responded, sequence is done)
        if tracking.is_enrolled:
            updated = await contact_tracking_dao.clear_enrollment(user_id, contact_id)
        else:
            updated = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)

        app_logger.info(f"Contact marked as responded: {contact_id}, temp={temperature}")

        return self._tracking_to_dict(updated)

    # =========================================================================
    # ONE-OFF MESSAGING (without sequence enrollment)
    # =========================================================================

    async def create_one_off_draft(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a draft email for manual sending (without sequence enrollment).

        This creates a draft that the user can review and send manually.
        Does NOT enroll the contact in any sequence.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            template_id: Optional template used

        Returns:
            Draft message dict

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
        # Verify contact is tracked
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Create draft message
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="draft_created",
            title="One-off email draft created",
            message_id=draft["id"],
        )

        app_logger.info(f"One-off draft created for contact: {contact_id}")

        return draft

    async def send_one_off_email(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send a one-off email without enrolling in a sequence.

        Creates and immediately sends an email, incrementing times_contacted.
        Does NOT create enrollment - just sends the message.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            template_id: Optional template used

        Returns:
            Sent message dict

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
        # Verify contact is tracked
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Create draft
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        # Send immediately
        await send_email(
            user_id=user_id,
            draft_id=draft["id"],
        )

        # Increment times_contacted
        await contact_tracking_dao.increment_times_contacted(user_id, contact_id)

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_sent",
            title="One-off email sent",
            message_id=draft["id"],
        )

        app_logger.info(f"One-off email sent to contact: {contact_id}")

        # Return the updated message
        return await outreach_messages_dao.get_by_id(draft["id"])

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

        Records the inbound message, marks contact as responded (sets temperature
        to 'warm', clears enrollment), and logs an activity.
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

        # If message was already recorded (duplicate), skip update
        if message is None:
            return

        # Mark contact as responded (sets temp='warm', clears enrollment)
        await self.mark_responded(
            user_id=user_id,
            contact_id=contact_id,
            temperature="warm",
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
            f"Contact {contact_id} responded, temperature set to warm"
        )

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _tracking_to_dict(self, tracking) -> Dict[str, Any]:
        """Convert tracking model to dict."""
        return {
            "user_id": tracking.user_id,
            "contact_id": tracking.contact_id,
            # Relationship state
            "temperature": tracking.temperature,
            "is_starred": tracking.is_starred,
            "notes": tracking.notes,
            "tags": tracking.tags,
            "how_we_met": tracking.how_we_met,
            "can_refer_me": tracking.can_refer_me,
            # Communication history
            "times_contacted": tracking.times_contacted,
            "last_contacted_at": tracking.last_contacted_at,
            "last_response_at": tracking.last_response_at,
            # Enrollment state
            "is_enrolled": tracking.is_enrolled,  # Derived property
            "sequence_id": tracking.sequence_id,
            "enrollment_status": tracking.enrollment_status,
            "current_step": tracking.current_step,
            "next_step_at": tracking.next_step_at,
            "draft_message_id": tracking.draft_message_id,
            "original_subject": tracking.original_subject,
            "error_message": tracking.error_message,
            "error_count": tracking.error_count,
            # Timestamps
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
