"""
ContactRelationshipManager - V2

Manages user's relationships with contacts - tracking, notes, and outreach enrollment.

V2 Redesign - Separated Concerns:
1. Relationship state (temperature: cold/warm/hot) - How well do we know this person?
2. Enrollment state (enrollment_status: draft_pending/awaiting_response/paused/NULL) - Are they in a sequence?

Note: Sequence CRUD (create, get, update, delete) is handled by SequenceManager.
This manager handles enrollment operations that modify contact_tracking state.

Key flows:
- Track contact → set temperature manually or via response
- Enroll in sequence → draft_pending → approve → awaiting_response → advance steps
- One-off emails → send without enrollment, increment times_contacted
- Response handling → set temperature to warm, clear enrollment, log activity
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contact_tracking_dao import (
    CONTACT_TEMPERATURES,
    contact_tracking_dao,
)
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.email_operations import (
    record_inbound_message,
    save_draft,
    scan_inbox_for_responses,
    send_email,
    update_draft,
)
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.contacts import (
    ContactActivityResponse,
    ContactTrackingResponse,
    TrackedContactListItem,
    TrackedContactWithDetails,
)
from melting.core.models.outreach import (
    ContactThread,
    InboxProcessingResult,
    OutreachMessageResponse,
    PendingDraft,
)
from melting.core.sequence_manager import sequence_manager
from melting.core.template_manager import template_manager
from melting.core.template_renderer import template_renderer
from melting.infra.logging import app_logger


class ContactRelationshipManager:
    """
    Business logic for user-contact relationships and outreach.

    Handles:
    - Contact tracking (track, untrack, update, get)
    - Relationship metadata (notes, tags, starred, how_we_met)
    - Enrollment workflow (enroll → draft → approve → send)
    - Step advancement (threshold-based progression)
    - Activity logging

    Note: Sequence CRUD is handled by SequenceManager. This manager handles
    enrollment operations that modify contact_tracking state.
    """

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
    ) -> ContactTrackingResponse:
        """
        Track a contact for outreach.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: Optional notes about the contact

        Returns:
            ContactTrackingResponse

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

        return ContactTrackingResponse.from_tracking(tracking)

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
    ) -> ContactTrackingResponse:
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

        return ContactTrackingResponse.from_tracking(tracking)

    async def get_tracked_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> TrackedContactWithDetails:
        """
        Get tracking record for a contact with full contact details.

        Returns TrackedContactWithDetails with contact info and nested tracking data.

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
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
    ) -> List[TrackedContactListItem]:
        """
        Get tracked contacts with optional filters.

        Returns list of TrackedContactListItem with contact details included.
        """
        rows = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            company_id=company_id,
            temperature=temperature,
            is_enrolled=is_enrolled,
            is_starred=is_starred,
            limit=limit,
        )

        return [TrackedContactListItem.from_row(row) for row in rows]

    # =========================================================================
    # ENROLLMENT WORKFLOW
    # =========================================================================

    async def enroll_contact(
        self,
        user_id: str,
        contact_id: str,
        sequence_id: str,
    ) -> ContactTrackingResponse:
        """
        Enroll contact in a sequence. Auto-generates draft from step 1 template.

        Creates initial draft from the sequence's step 1 template and sets
        status to draft_pending.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            sequence_id: Sequence UUID

        Returns:
            ContactTrackingResponse

        Raises:
            ResourceNotFoundException: Contact not tracked or sequence not found
            ValidationException: Contact has no email or sequence has no steps
        """
        # Verify contact is tracked
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Verify contact has an email address (required for email sequences)
        contact = await companies_dao.get_contact(contact_id)
        if not contact or not contact.email:
            raise ValidationException("Contact does not have an email address")

        # Verify sequence exists and has steps (via SequenceManager)
        seq = await sequence_manager.get_sequence_by_id(sequence_id, user_id)
        if not seq:
            raise ResourceNotFoundException("Sequence not found")
        if not seq.steps:
            raise ValidationException("Sequence has no steps")

        # Get template for step 1
        template_id = seq.steps[0].get("template_id")
        if not template_id:
            raise ValidationException("Step 1 has no template")

        # Render template with contact data
        rendered = await template_manager.render_template(
            user_id=user_id,
            template_id=template_id,
            contact_id=contact_id,
        )

        # Create draft with rendered content
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=rendered["subject"],
            body=rendered["body"],
            template_id=template_id,
        )

        # Enroll in sequence
        updated = await contact_tracking_dao.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
            draft_message_id=draft.id,
        )

        app_logger.info(f"Contact enrolled: {contact_id} in sequence {sequence_id}")

        return ContactTrackingResponse.from_tracking(updated)

    async def unenroll_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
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

        return ContactTrackingResponse.from_tracking(updated)

    async def approve_draft(
        self,
        user_id: str,
        contact_id: str,
        edited_subject: Optional[str] = None,
        edited_body: Optional[str] = None,
        attach_resume: bool = False,
    ) -> ContactTrackingResponse:
        """
        Approve pending draft and send email.

        Sends the draft email and sets enrollment_status to awaiting_response.
        Also increments times_contacted (handled by mark_sent in DAO).

        Args:
            edited_subject: Optional edited subject to override draft
            edited_body: Optional edited body to override draft
            attach_resume: Whether to attach user's resume

        Raises:
            ValidationException: No pending draft
        """
        # Get tracking record
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.enrollment_status != "draft_pending":
            raise ValidationException("No pending draft for this contact")

        if not tracking.draft_message_id:
            raise ValidationException("Draft message not found")

        # Get sequence to calculate next step time (via SequenceManager)
        seq = await sequence_manager.get_sequence_by_id(tracking.sequence_id, user_id)
        current_step = tracking.current_step

        # Calculate next_step_at based on sequence step delay
        next_step_at = None
        if seq and current_step < len(seq.steps):
            next_step_config = seq.steps[current_step]  # 0-indexed, current_step is 1-indexed
            delay_days = next_step_config["delay_days"]
            next_step_at = datetime.now(timezone.utc) + timedelta(days=delay_days)

        # Get existing thread ID for follow-ups (last thread in array, if any)
        existing_thread_id = tracking.gmail_thread_ids[-1] if tracking.gmail_thread_ids else None

        # Re-render placeholders in edited content (allows inserting {{contact.first_name}} etc.)
        if edited_subject is not None or edited_body is not None:
            # Get the draft to use as fallback for non-edited fields
            draft = await outreach_messages_dao.get_by_id(tracking.draft_message_id)
            rendered = await template_renderer.preview_template_content(
                user_id=user_id,
                subject_template=edited_subject if edited_subject is not None else (draft.subject or ""),
                body_template=edited_body if edited_body is not None else draft.body,
                contact_id=contact_id,
            )
            edited_subject = rendered["subject"]
            edited_body = rendered["body"]

        # Send email (with optional edits and resume attachment)
        # Pass existing thread_id for follow-ups (step 2+), None for step 1
        result = await send_email(
            user_id=user_id,
            draft_id=tracking.draft_message_id,
            sequence_id=tracking.sequence_id,
            sequence_step=current_step,
            subject=edited_subject,
            body=edited_body,
            attach_resume=attach_resume,
            gmail_thread_id=existing_thread_id,
        )

        # Mark as sent, appending thread_id (first message) or preserving (follow-ups)
        updated = await contact_tracking_dao.mark_sent(
            user_id=user_id,
            contact_id=contact_id,
            next_step_at=next_step_at or datetime.now(timezone.utc) + timedelta(days=3),
            gmail_thread_id=result.gmail_thread_id,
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

        return ContactTrackingResponse.from_tracking(updated)

    async def get_pending_drafts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
    ) -> List[PendingDraft]:
        """
        Get contacts with pending drafts for approval.

        Args:
            user_id: The user ID
            company_id: Optional company ID to filter drafts by
        """
        rows = await contact_tracking_dao.get_pending_drafts(user_id, company_id)
        return [PendingDraft.from_row(row) for row in rows]

    async def pause_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """
        Pause contact's sequence enrollment.

        Sets enrollment_status to 'paused'. The contact remains enrolled but
        no further steps will be processed until resumed.

        Raises:
            ValidationException: Contact not enrolled in a sequence
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        if tracking.enrollment_status == "paused":
            raise ValidationException("Contact is already paused")

        updated = await contact_tracking_dao.pause_enrollment(user_id, contact_id)

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_paused",
            title="Sequence paused",
        )

        app_logger.info(f"Contact enrollment paused: {contact_id}")

        return ContactTrackingResponse.from_tracking(updated)

    async def resume_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """
        Resume contact's paused sequence enrollment.

        Restores enrollment_status to appropriate state (draft_pending or awaiting_response).

        Raises:
            ValidationException: Contact not paused
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.enrollment_status != "paused":
            raise ValidationException("Contact is not paused")

        updated = await contact_tracking_dao.resume_enrollment(user_id, contact_id)

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_resumed",
            title="Sequence resumed",
        )

        app_logger.info(f"Contact enrollment resumed: {contact_id}")

        return ContactTrackingResponse.from_tracking(updated)

    # =========================================================================
    # STEP ADVANCEMENT
    # =========================================================================

    async def advance_step(
        self,
        user_id: str,
        contact_id: str,
        next_step: int,
    ) -> ContactTrackingResponse:
        """
        Advance contact to next sequence step. Auto-generates draft from step template.

        If next_step exceeds sequence length, marks as exhausted.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            next_step: Step number to advance to (1-indexed)

        Returns:
            ContactTrackingResponse
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Get sequence to check total steps (via SequenceManager)
        seq = await sequence_manager.get_sequence_by_id(tracking.sequence_id, user_id)
        if not seq:
            raise ValidationException("Contact not enrolled in a sequence")

        total_steps = len(seq.steps)

        # If we've exceeded the sequence, mark as exhausted
        if next_step > total_steps:
            updated = await contact_tracking_dao.mark_exhausted(user_id, contact_id)
            app_logger.info(f"Sequence exhausted for contact: {contact_id}")
            return ContactTrackingResponse.from_tracking(updated)

        # Get template for next step (0-indexed in array, 1-indexed step number)
        step_config = seq.steps[next_step - 1]
        template_id = step_config.get("template_id")
        if not template_id:
            raise ValidationException(f"Step {next_step} has no template")

        # Render template with contact data
        rendered = await template_manager.render_template(
            user_id=user_id,
            template_id=template_id,
            contact_id=contact_id,
        )

        # Get last thread ID to continue conversation (if any)
        last_thread_id = tracking.gmail_thread_ids[-1] if tracking.gmail_thread_ids else None

        # Create draft for next step (in existing thread if available)
        # Note: subject may be None for follow-ups (they continue same Gmail thread)
        draft = await save_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=rendered["subject"],
            body=rendered["body"],
            template_id=template_id,
            gmail_thread_id=last_thread_id,
        )

        # Advance to next step
        updated = await contact_tracking_dao.advance_step(
            user_id=user_id,
            contact_id=contact_id,
            new_step=next_step,
            draft_message_id=draft.id,
        )

        app_logger.info(f"Advanced to step {next_step} for contact: {contact_id}")

        return ContactTrackingResponse.from_tracking(updated)

    # =========================================================================
    # TEMPERATURE & RESPONSE HANDLING
    # =========================================================================

    async def set_temperature(
        self,
        user_id: str,
        contact_id: str,
        temperature: str,
    ) -> ContactTrackingResponse:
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
        # Preserve 'responded' status so they show in Outreach completed section
        if tracking.is_enrolled:
            updated = await contact_tracking_dao.clear_enrollment(
                user_id, contact_id, terminal_status="responded"
            )
        else:
            updated = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)

        app_logger.info(f"Contact marked as responded: {contact_id}, temp={temperature}")

        return ContactTrackingResponse.from_tracking(updated)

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
    ) -> OutreachMessageResponse:
        """
        Create or update a draft email for a contact.

        If the contact has a pending sequence draft (enrollment_status='draft_pending'),
        this updates that existing draft. Otherwise, creates a new one-off draft.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            template_id: Optional template used

        Returns:
            OutreachMessageResponse

        Raises:
            ResourceNotFoundException: Contact not tracked
        """
        # Verify contact is tracked
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # If contact has a pending sequence draft, update it instead of creating new
        if tracking.enrollment_status == "draft_pending" and tracking.draft_message_id:
            draft = await update_draft(
                user_id=user_id,
                message_id=tracking.draft_message_id,
                subject=subject,
                body=body,
            )

            # Log activity
            await contact_tracking_dao.create_activity(
                user_id=user_id,
                contact_id=contact_id,
                activity_type="draft_updated",
                title="Sequence draft updated",
                message_id=draft.id,
            )

            app_logger.info(f"Sequence draft updated for contact: {contact_id}")

            return draft

        # Otherwise create a new one-off draft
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
            message_id=draft.id,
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
        attach_resume: bool = False,
        links: Optional[List[Dict[str, Any]]] = None,
        gmail_thread_id: Optional[str] = None,
    ) -> OutreachMessageResponse:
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
            attach_resume: Whether to attach user's resume
            links: Optional list of links to append to body [{"url": "...", "label": "..."}]
            gmail_thread_id: Optional thread ID to continue existing conversation
                             (user explicitly selects from thread picker)

        Returns:
            OutreachMessageResponse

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

        # Send immediately with attachments (and optional thread_id for continuing conversation)
        result = await send_email(
            user_id=user_id,
            draft_id=draft.id,
            attach_resume=attach_resume,
            links=links,
            gmail_thread_id=gmail_thread_id,
        )

        # Increment times_contacted and append thread_id to history
        await contact_tracking_dao.increment_times_contacted(
            user_id=user_id,
            contact_id=contact_id,
            gmail_thread_id=result.gmail_thread_id,
        )

        # Log activity
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_sent",
            title="One-off email sent",
            message_id=draft.id,
        )

        app_logger.info(f"One-off email sent to contact: {contact_id}")

        # Return the sent message
        return result

    async def get_contact_threads(
        self,
        user_id: str,
        contact_id: str,
    ) -> List[ContactThread]:
        """
        Get Gmail threads for a contact (for thread picker UI).

        Returns list of threads with subject and last activity, most recent first.
        Used by frontend to show "New conversation" or "Continue conversation: [Subject]".

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of ContactThread models
        """
        rows = await outreach_messages_dao.get_contact_threads(user_id, contact_id)
        return [ContactThread(**row) for row in rows]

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
    ) -> ContactActivityResponse:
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
            ContactActivityResponse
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

        return ContactActivityResponse.from_activity(activity)

    async def get_activities(
        self,
        user_id: str,
        contact_id: str,
        limit: int = 50,
    ) -> List[ContactActivityResponse]:
        """
        Get activity timeline for a contact.
        """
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
        """
        Get recent activities across all contacts.
        """
        activities = await contact_tracking_dao.get_recent_activities(
            user_id=user_id,
            limit=limit,
        )
        # get_recent_activities returns dicts (joined query), use from_row
        return [ContactActivityResponse.from_row(a) for a in activities]

    # =========================================================================
    # INBOX MONITORING
    # =========================================================================

    async def process_inbox_responses(self, user_id: str) -> InboxProcessingResult:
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
            InboxProcessingResult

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
            return InboxProcessingResult()

        # Extract contact IDs
        contact_ids = [c["contact_id"] for c in enrolled_contacts]

        # Get sent messages with thread IDs for these contacts
        sent_messages = await outreach_messages_dao.get_sent_messages_with_thread_ids(
            user_id=user_id,
            contact_ids=contact_ids,
        )

        if not sent_messages:
            app_logger.info(f"User {user_id}: no sent messages with thread IDs")
            return InboxProcessingResult()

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

        return InboxProcessingResult(
            responses_detected=len(responses),
            contacts_processed=contacts_processed,
        )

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
            message_id=message.id,
            metadata={"from_email": response["from_email"]},
        )

        app_logger.info(
            f"Contact {contact_id} responded, temperature set to warm"
        )

    # =========================================================================
    # UNIFIED OUTREACH API (MCP-friendly)
    # =========================================================================

    async def save_message_draft(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Save an email draft for any contact (unified API).

        Automatically routes based on contact state:
        - If contact has pending sequence step: updates that draft
        - If contact not in sequence: creates/updates one-off draft

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body (fully written)
            template_id: Optional template ID this was based on

        Returns:
            dict with draft_id, draft_type, contact_name, subject
        """
        # Use existing create_one_off_draft which already handles routing
        draft = await self.create_one_off_draft(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        # Get contact info for response
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        contact = await companies_dao.get_contact(contact_id)
        contact_name = f"{contact.first_name} {contact.last_name}".strip() if contact else "Unknown"

        # Determine draft type
        draft_type = "sequence" if tracking and tracking.enrollment_status == "draft_pending" else "one_off"

        return {
            "draft_id": draft.id,
            "draft_type": draft_type,
            "contact_id": contact_id,
            "contact_name": contact_name,
            "subject": draft.subject,
        }

    async def send_message(
        self,
        user_id: str,
        contact_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        template_id: Optional[str] = None,
        attach_resume: bool = False,
        gmail_thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an email to any contact (unified API).

        Automatically routes based on contact state:
        - If contact has pending draft (sequence or one-off): sends that draft
          (subject/body override the draft if provided)
        - If no pending draft: sends new email with provided subject/body

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject (optional if pending draft exists)
            body: Email body (optional if pending draft exists)
            template_id: Optional template ID used
            attach_resume: Whether to attach resume
            gmail_thread_id: Thread ID to reply in existing conversation

        Returns:
            dict with message_id, gmail_message_id, sent_at, message_type
        """
        # Check contact state
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Check for pending sequence draft
        if tracking.enrollment_status == "draft_pending" and tracking.draft_message_id:
            # Send sequence draft via approve_draft
            result = await self.approve_draft(
                user_id=user_id,
                contact_id=contact_id,
                edited_subject=subject,
                edited_body=body,
                attach_resume=attach_resume,
            )
            return {
                "message_id": tracking.draft_message_id,
                "gmail_message_id": result.gmail_thread_ids[-1] if result.gmail_thread_ids else None,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "message_type": "sequence",
            }

        # Check for pending one-off draft
        drafts = await outreach_messages_dao.get_user_messages(
            user_id=user_id,
            contact_id=contact_id,
            status="draft",
            limit=1,
        )

        if drafts:
            # Send the one-off draft
            draft = drafts[0]
            final_subject = subject or draft.subject
            final_body = body or draft.body

            result = await send_email(
                user_id=user_id,
                draft_id=draft.id,
                subject=final_subject,
                body=final_body,
                attach_resume=attach_resume,
                gmail_thread_id=gmail_thread_id,
            )

            # Update contact tracking
            await contact_tracking_dao.increment_times_contacted(
                user_id=user_id,
                contact_id=contact_id,
                gmail_thread_id=result.gmail_thread_id,
            )

            return {
                "message_id": result.id,
                "gmail_message_id": result.gmail_message_id,
                "sent_at": result.sent_at.isoformat() if result.sent_at else None,
                "message_type": "one_off",
            }

        # No pending draft - send new one-off email
        if not subject or not body:
            raise ValidationException("subject and body required when no pending draft exists")

        result = await self.send_one_off_email(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
            attach_resume=attach_resume,
            gmail_thread_id=gmail_thread_id,
        )

        return {
            "message_id": result.id,
            "gmail_message_id": result.gmail_message_id,
            "sent_at": result.sent_at.isoformat() if result.sent_at else None,
            "message_type": "one_off",
        }

    async def get_outreach_inbox(self, user_id: str) -> Dict[str, Any]:
        """
        Get outreach inbox - pending drafts and contacts who replied.

        Returns:
            dict with pending_drafts, new_replies, draft_count, reply_count
        """
        # Get sequence drafts (enrollment_status='draft_pending')
        sequence_drafts = await contact_tracking_dao.get_pending_drafts(user_id)

        # Get one-off drafts (status='draft' in outreach_messages)
        one_off_messages = await outreach_messages_dao.get_drafts_for_user(user_id)

        # Format one-off drafts to match sequence draft structure
        one_off_drafts = []
        for msg in one_off_messages:
            # Skip if this is a sequence draft (already in sequence_drafts)
            # Sequence drafts have sequence_id set
            if msg.sequence_id:
                continue

            # Get contact info
            contact = await companies_dao.get_contact(msg.contact_id)
            company_name = ""
            if contact and contact.company_id:
                company = await companies_dao.get_by_id(contact.company_id)
                company_name = company.name if company else ""

            one_off_drafts.append({
                "id": msg.id,
                "contact_id": msg.contact_id,
                "contact": {
                    "first_name": contact.first_name if contact else "",
                    "last_name": contact.last_name if contact else "",
                    "email": contact.email if contact else "",
                    "title": contact.title if contact else None,
                    "company_name": company_name,
                },
                "sequence": None,  # One-off, no sequence
                "subject": msg.subject or "",
                "body": msg.body,
                "created_at": msg.created_at,
                "draft_type": "one_off",
            })

        # Add draft_type to sequence drafts
        for draft in sequence_drafts:
            draft["draft_type"] = "sequence"

        # Get contacts needing follow-up (they replied, we haven't)
        contacts_needing_followup = await contact_tracking_dao.get_contacts_needing_followup(user_id)

        # Format replies
        # These are contacts who replied to us, so name/email must exist
        new_replies = []
        for contact in contacts_needing_followup:
            new_replies.append({
                "contact_id": contact["contact_id"],
                "contact_name": f"{contact['first_name']} {contact['last_name']}".strip(),
                "company_name": contact["company_name"],  # Can be NULL from LEFT JOIN
                "email": contact["email"],
                "last_response_at": contact["last_response_at"],
            })

        all_drafts = sequence_drafts + one_off_drafts

        return {
            "pending_drafts": all_drafts,
            "new_replies": new_replies,
            "draft_count": len(all_drafts),
            "reply_count": len(new_replies),
        }

    async def get_conversation_with_threads(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """
        Get conversation history grouped by thread (unified API).

        Returns messages grouped by Gmail thread, with thread IDs for replying.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            dict with threads (each containing messages) and total_messages
        """
        # Get all messages for this contact
        messages = await outreach_messages_dao.get_conversation_with_contact(user_id, contact_id)

        # Group by gmail_thread_id
        threads_map: Dict[str, Dict[str, Any]] = {}

        for msg in messages:
            thread_id = msg.gmail_thread_id or f"no_thread_{msg.id}"

            if thread_id not in threads_map:
                threads_map[thread_id] = {
                    "gmail_thread_id": msg.gmail_thread_id,
                    "subject": msg.subject or "(No subject)",
                    "last_activity": msg.sent_at or msg.created_at,
                    "messages": [],
                }

            threads_map[thread_id]["messages"].append({
                "direction": msg.direction,
                "body": msg.body,
                "sent_at": (msg.sent_at or msg.created_at).isoformat() if (msg.sent_at or msg.created_at) else None,
                "subject": msg.subject,
            })

            # Update last_activity if this message is newer
            msg_time = msg.sent_at or msg.created_at
            if msg_time and msg_time > threads_map[thread_id]["last_activity"]:
                threads_map[thread_id]["last_activity"] = msg_time

        # Convert to list and sort by last_activity (newest first)
        threads = list(threads_map.values())
        threads.sort(key=lambda t: t["last_activity"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        # Format last_activity as ISO string
        for thread in threads:
            if thread["last_activity"]:
                thread["last_activity"] = thread["last_activity"].isoformat()

        total_messages = sum(len(t["messages"]) for t in threads)

        return {
            "threads": threads,
            "total_messages": total_messages,
        }


# Singleton instance
contact_relationship_manager = ContactRelationshipManager()
