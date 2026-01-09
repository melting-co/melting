"""Manager for sequence CRUD, enrollment operations, and draft generation."""

import json
from collections import Counter
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contact_relationships_dao import contact_relationships_dao
from melting.core.dao.contacts_dao import contacts_dao
from melting.core.dao.models import (
    CompanySequence,
    EnrollmentStatus,
    PersonalizationLevel,
    SequenceEnrollment,
    SequenceStatus,
    SequenceStep,
    SequenceTemplateType,
)
from melting.core.dao.notifications_dao import notifications_dao
from melting.core.dao.sequences_dao import sequences_dao
from melting.core.dao.templates_dao import templates_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.utils.datetime_utils import add_business_days


# =============================================================================
# Default Sequence Template
# =============================================================================

_INITIAL_TEMPLATE = """Hi {{contact_first_name}},

I came across {{company_name}} and was impressed by what you're building. I'm currently exploring opportunities and would love to learn more about the team.

Would you have 15 minutes for a quick chat?

Thanks,
{{user_first_name}}"""

_FOLLOWUP_1_TEMPLATE = """Hi {{contact_first_name}},

Just floating this back up - I know things get busy!

Would still love to connect if you have a few minutes. Happy to work around your schedule.

Thanks,
{{user_first_name}}"""

_FINAL_TEMPLATE = """Hi {{contact_first_name}},

I'll keep this brief - I know you're busy.

Just wanted to express my continued interest in connecting. If now isn't a good time, no worries at all. Feel free to reach out if things open up on your end.

Thanks for your time,
{{user_first_name}}"""

DEFAULT_SEQUENCE_TEMPLATE: Dict[str, Any] = {
    "name": "Outreach Sequence",
    "description": "3-step outreach: initial email + 2 follow-ups",
    "steps": [
        {
            "step_number": 1,
            "delay_days": 0,
            "email_type": "initial",
            "subject_template": "Quick question about {{company_name}}",
            "body_template": _INITIAL_TEMPLATE,
        },
        {
            "step_number": 2,
            "delay_days": 4,
            "email_type": "followup_1",
            "subject_template": "Re: {{original_subject}}",
            "body_template": _FOLLOWUP_1_TEMPLATE,
        },
        {
            "step_number": 3,
            "delay_days": 6,  # Day 10 total
            "email_type": "final",
            "subject_template": "Re: {{original_subject}}",
            "body_template": _FINAL_TEMPLATE,
        },
    ],
}


# =============================================================================
# Advance Reason Enum
# =============================================================================


class AdvanceReason(str, Enum):
    """Reason for advancing an enrollment to the next step."""

    DRAFT_SENT = "draft_sent"  # User sent the expected draft (DRAFT_PENDING -> next)
    SKIP = "skip"  # User skipped without sending
    RESPONSE_RECEIVED = "response_received"  # Contact replied (exits sequence)

# =============================================================================
# Request Models (API layer)
# =============================================================================


class CreateSequenceRequest(BaseModel):
    """Request to create a sequence (uses defaults)."""

    name: Optional[str] = None


class UpdateSequenceRequest(BaseModel):
    """Request to update sequence steps."""

    steps: List[SequenceStep]


class EnrollContactsRequest(BaseModel):
    """Request to enroll contacts in a sequence."""

    contact_ids: List[str]


class UpdateDraftRequest(BaseModel):
    """Request to update a draft."""

    subject: str
    body: str


class SequenceManager:
    """Manages sequences and enrollments."""

    # ==========================================================================
    # Sequence CRUD
    # ==========================================================================

    async def get_sequence_for_company(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[CompanySequence]:
        """Get the sequence for a user+company."""
        return await sequences_dao.get_sequence_for_company(user_id, company_id)

    async def get_sequence_with_enrollments(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get sequence with all enrollments and stats.

        Returns combined data for UI display, including contact relationship data.
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            return None

        enrollments = await sequences_dao.get_enrollments_for_sequence(sequence.id)

        # Batch fetch contacts and relationships for all enrollments
        contact_ids = [e.contact_id for e in enrollments]
        contacts_map = await contacts_dao.get_by_ids(contact_ids)
        relationships = await contact_relationships_dao.get_relationships_for_contacts(
            user_id, contact_ids
        )

        # Enrich enrollments with contact info, relationship data, and step info
        total_steps = len(sequence.steps)
        enriched_enrollments = []
        for e in enrollments:
            contact = contacts_map.get(e.contact_id)
            relationship = relationships.get(e.contact_id)

            # Build step_info if enrollment is on a valid step
            step_info = None
            if e.current_step <= total_steps:
                step = sequence.steps[e.current_step - 1]
                step_info = {
                    "step_number": step.step_number,
                    "total_steps": total_steps,
                    "email_type": step.email_type,
                }
            else:
                # Past last step - awaiting final response window
                step_info = {
                    "step_number": e.current_step,
                    "total_steps": total_steps,
                    "email_type": "awaiting_response",
                }

            enriched_enrollments.append(
                {
                    **e.model_dump(),
                    "contact": {
                        "id": contact["id"] if contact else None,
                        "first_name": contact["first_name"] if contact else None,
                        "last_name": contact["last_name"] if contact else None,
                        "email": contact["email"] if contact else None,
                        "title": contact["title"] if contact else None,
                        "linkedin_url": contact["linkedin_url"] if contact else None,
                        "enriched_at": contact["enriched_at"] if contact else None,
                    }
                    if contact
                    else None,
                    "relationship": relationship,
                    "step_info": step_info,
                }
            )

        return {
            "sequence": sequence.model_dump(),
            "enrollments": enriched_enrollments,
            "stats": {
                "enrolled_count": sequence.enrolled_count,
                "completed_count": sequence.completed_count,
                "responded_count": sequence.responded_count,
                "pending_draft_count": sequence.pending_draft_count,
            },
        }

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        request: Optional[CreateSequenceRequest] = None,
    ) -> CompanySequence:
        """
        Create a new sequence for a company using the default template.

        Args:
            user_id: The user ID
            company_id: The company ID
            request: Optional request with custom name

        Returns:
            Created sequence
        """
        # Check if sequence already exists
        existing = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if existing:
            raise ValidationException("Sequence already exists for this company")

        # Use default template
        steps = [step.copy() for step in DEFAULT_SEQUENCE_TEMPLATE["steps"]]

        # Create sequence with defaults
        name = (request.name if request else None) or DEFAULT_SEQUENCE_TEMPLATE["name"]
        sequence = await sequences_dao.create_sequence(
            user_id=user_id,
            company_id=company_id,
            name=name,
            template_type=SequenceTemplateType.STANDARD_OUTREACH,
            personalization_level=PersonalizationLevel.TEMPLATES_ONLY,
            steps=steps,
        )

        app_logger.info(
            f"Created sequence {sequence.id} for user {user_id}, company {company_id}"
        )

        return sequence

    async def update_sequence(
        self,
        user_id: str,
        company_id: str,
        request: UpdateSequenceRequest,
    ) -> CompanySequence:
        """
        Update sequence steps.

        Args:
            user_id: The user ID
            company_id: The company ID
            request: Update request with steps

        Returns:
            Updated sequence
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        # Validate and update steps
        self._validate_steps(request.steps)
        updated = await sequences_dao.update_sequence_steps(
            sequence.id, [s.model_dump() for s in request.steps]
        )

        app_logger.info(f"Updated sequence {sequence.id}")

        return updated

    async def activate_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> Dict[str, Any]:
        """Activate a sequence and immediately generate first drafts.

        Returns:
            Dict with 'sequence' and 'drafts_generated' count
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        if sequence.status == SequenceStatus.ACTIVE:
            raise ValidationException("Sequence is already active")

        if sequence.enrolled_count == 0:
            raise ValidationException("Cannot activate sequence with no enrollments")

        # Update sequence status first
        updated = await sequences_dao.update_sequence_status(
            sequence.id, SequenceStatus.ACTIVE
        )

        # Get all enrollments and immediately generate drafts for step 1
        enrollments = await sequences_dao.get_enrollments_for_sequence(sequence.id)
        drafts_generated = 0
        for enrollment in enrollments:
            if enrollment.status == EnrollmentStatus.ACTIVE and enrollment.current_step == 1:
                # Generate draft immediately for step 1 enrollments
                try:
                    draft = await self.generate_draft_for_enrollment(enrollment.id)
                    if draft:
                        drafts_generated += 1
                except Exception as e:
                    app_logger.warning(
                        f"Failed to generate draft for enrollment {enrollment.id}: {e}"
                    )
                    # Continue with other enrollments even if one fails

        app_logger.info(
            f"Started sequence {sequence.id}, generated {drafts_generated} drafts"
        )

        return {
            "sequence": updated,
            "drafts_generated": drafts_generated,
        }

    async def pause_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> CompanySequence:
        """Pause a sequence (stop generating drafts)."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        updated = await sequences_dao.update_sequence_status(
            sequence.id, SequenceStatus.PAUSED
        )

        app_logger.info(f"Paused sequence {sequence.id}")

        return updated

    async def delete_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> bool:
        """Delete a sequence and all enrollments."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        result = await sequences_dao.delete_sequence(sequence.id)

        app_logger.info(f"Deleted sequence {sequence.id}")

        return result

    # ==========================================================================
    # Enrollment Management
    # ==========================================================================

    async def enroll_contacts(
        self,
        user_id: str,
        company_id: str,
        contact_ids: List[str],
    ) -> Dict[str, Any]:
        """
        Enroll contacts in the sequence.

        Auto-creates sequence if none exists.
        Auto-activates sequence and generates drafts immediately.
        Auto-enriches contacts that haven't been enriched yet (uses Apollo credits).

        Args:
            user_id: The user ID
            company_id: The company ID
            contact_ids: List of contact IDs to enroll

        Returns:
            Summary of enrollments including enrichment results
        """
        from melting.core.company.company_manager import company_manager

        # Auto-create sequence if none exists
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            sequence = await self.create_sequence(user_id, company_id)
            app_logger.info(f"Auto-created sequence for company {company_id}")

        # Auto-activate if in draft status
        if sequence.status == SequenceStatus.DRAFT:
            sequence = await sequences_dao.update_sequence_status(
                sequence.id, SequenceStatus.ACTIVE
            )
            app_logger.info(f"Auto-activated sequence {sequence.id}")

        enrolled = []
        already_enrolled = []
        errors = []
        drafts_generated = 0
        contacts_enriched = 0
        contacts_no_email = []

        for contact_id in contact_ids:
            # Check if already enrolled
            existing = await sequences_dao.get_enrollment_for_contact(
                sequence.id, contact_id
            )
            if existing:
                already_enrolled.append(contact_id)
                continue

            # Verify contact exists and belongs to company
            contact = await contacts_dao.get_by_id(contact_id)
            if not contact:
                errors.append({"contact_id": contact_id, "error": "Contact not found"})
                continue
            if str(contact["company_id"]) != company_id:
                errors.append({"contact_id": contact_id, "error": "Wrong company"})
                continue

            # Auto-enrich contact if not already enriched (uses 1 Apollo credit)
            if not contact.get("enriched_at"):
                try:
                    enriched_contact = await company_manager.enrich_contact(
                        contact_id=contact_id,
                        user_id=user_id,
                        reveal_personal_emails=True,
                        reveal_phone_number=False,
                    )
                    contacts_enriched += 1
                    # Refresh contact data after enrichment
                    contact = await contacts_dao.get_by_id(contact_id)
                    app_logger.info(
                        f"Auto-enriched contact {contact_id} on enrollment"
                    )
                except Exception as e:
                    app_logger.warning(
                        f"Failed to auto-enrich contact {contact_id}: {e}"
                    )
                    # Continue with enrollment even if enrichment fails

            # Cannot enroll contacts without email (after enrichment attempt)
            if not contact.get("email"):
                contacts_no_email.append(contact_id)
                continue

            # Calculate next_step_at if sequence is active
            next_step_at = None
            if sequence.status == SequenceStatus.ACTIVE:
                step = sequence.steps[0]  # First step
                next_step_at = add_business_days(datetime.utcnow(), step.delay_days)

            # Create enrollment
            enrollment = await sequences_dao.create_enrollment(
                sequence_id=sequence.id,
                contact_id=contact_id,
                next_step_at=next_step_at,
            )
            enrolled.append(contact_id)

            # Auto-generate draft if sequence is active
            if sequence.status == SequenceStatus.ACTIVE:
                try:
                    draft = await self.generate_draft_for_enrollment(enrollment.id)
                    if draft:
                        drafts_generated += 1
                except Exception as e:
                    app_logger.warning(
                        f"Failed to auto-generate draft for enrollment {enrollment.id}: {e}"
                    )
                    # Continue - enrollment is created, draft can be generated later

        # Update enrolled count
        if enrolled:
            await sequences_dao.increment_enrolled_count(sequence.id, len(enrolled))

        app_logger.info(
            f"Enrolled {len(enrolled)} contacts in sequence {sequence.id}, "
            f"{len(already_enrolled)} already enrolled, {contacts_enriched} enriched, "
            f"{len(contacts_no_email)} without email, {drafts_generated} drafts generated"
        )

        return {
            "enrolled": enrolled,
            "already_enrolled": already_enrolled,
            "errors": errors,
            "enrolled_count": len(enrolled),
            "drafts_generated": drafts_generated,
            "contacts_enriched": contacts_enriched,
            "contacts_no_email": contacts_no_email,
        }

    async def unenroll_contact(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> bool:
        """Unenroll a contact from the sequence."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        was_draft_pending = enrollment.status == EnrollmentStatus.DRAFT_PENDING

        result = await sequences_dao.delete_enrollment(enrollment_id)

        # Update stats
        if result:
            await sequences_dao.increment_enrolled_count(sequence.id, -1)
            if was_draft_pending:
                await sequences_dao.increment_pending_draft_count(sequence.id, -1)

        app_logger.info(f"Unenrolled {enrollment_id} from sequence {sequence.id}")

        return result

    # =========================================================================
    # ENROLLMENT STATUS METHODS
    # =========================================================================

    async def pause_enrollment(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> SequenceEnrollment:
        """Pause an enrollment (stop sending to this contact)."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        was_draft_pending = enrollment.status == EnrollmentStatus.DRAFT_PENDING

        updated = await sequences_dao.update_enrollment_status(
            enrollment_id, EnrollmentStatus.PAUSED
        )

        if was_draft_pending:
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)

        return updated

    async def resume_enrollment(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> SequenceEnrollment:
        """
        Resume a paused enrollment.

        Generates a draft for the current step and moves to DRAFT_PENDING.
        Contact will appear in "Needs Action" after resume.
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        if enrollment.status != EnrollmentStatus.PAUSED:
            raise ValidationException("Enrollment is not paused")

        # Set status to active first so draft generation works
        await sequences_dao.update_enrollment_status(
            enrollment_id, EnrollmentStatus.ACTIVE.value
        )

        # Generate draft for current step - this will set status to DRAFT_PENDING
        try:
            await self.generate_draft_for_enrollment(enrollment_id)
            app_logger.info(f"Resumed enrollment {enrollment_id}, draft generated")
        except Exception as e:
            app_logger.warning(
                f"Failed to generate draft on resume for {enrollment_id}: {e}"
            )
            # Still resumed, just without draft - scheduler will pick it up

        # Fetch and return updated enrollment
        updated = await sequences_dao.get_enrollment_by_id(enrollment_id)
        return updated

    # ==========================================================================
    # Unified Enrollment Advancement
    # ==========================================================================

    async def advance_enrollment(
        self,
        enrollment_id: str,
        reason: AdvanceReason,
        sent_subject: Optional[str] = None,
        contact_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Unified entry point for all enrollment state transitions.

        Args:
            enrollment_id: Enrollment UUID
            reason: Why we're advancing (DRAFT_SENT, SKIP, RESPONSE_RECEIVED)
            sent_subject: Email subject for thread tracking (only needed on first send)
            contact_info: Contact details for notification (only for RESPONSE_RECEIVED)
                         Keys: first_name, last_name, company_name

        Returns:
            Dict with:
            - status: "advanced" | "engaged"
            - reason: The advance reason
            - current_step: New step number (if advanced)
            - total_steps: Total steps in sequence
            - next_step_at: ISO timestamp of next step (if advanced)
            - is_engaged: True if status is "engaged"

        Raises:
            ValidationException: If enrollment/sequence not found
        """
        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment:
            raise ValidationException("Enrollment not found")

        sequence = await sequences_dao.get_sequence_by_id(enrollment.sequence_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        # Handle response - exits sequence with engagement
        if reason == AdvanceReason.RESPONSE_RECEIVED:
            return await self._exit_with_engagement(
                enrollment, sequence, contact_info
            )

        # Handle all other reasons - advance to next step
        return await self._advance_to_next_step(
            enrollment,
            sequence,
            record_send=(reason != AdvanceReason.SKIP),
            subject=sent_subject,
        )

    async def _advance_to_next_step(
        self,
        enrollment: SequenceEnrollment,
        sequence: CompanySequence,
        record_send: bool,
        subject: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Core advancement logic - shared by DRAFT_SENT and SKIP.

        Args:
            enrollment: The enrollment to advance
            sequence: The parent sequence
            record_send: True to update last_sent_at (False for SKIP)
            subject: Email subject for thread tracking on first send
        """
        now = datetime.utcnow()
        current_step = enrollment.current_step
        next_step = current_step + 1
        total_steps = len(sequence.steps)
        is_past_last_step = next_step > total_steps

        # Clear draft if present and update pending count
        was_draft_pending = enrollment.status == EnrollmentStatus.DRAFT_PENDING
        if enrollment.draft_message_id:
            await sequences_dao.clear_enrollment_draft(enrollment.id)
        if was_draft_pending:
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)

        # Calculate next timing
        if is_past_last_step:
            # Past final step - enter response window
            next_step_at = add_business_days(now, sequence.final_response_window_days)
        else:
            next_step_def = sequence.steps[next_step - 1]
            next_step_at = add_business_days(now, next_step_def.delay_days)

        # Save original subject for Re: threading on first send
        original_subject = None
        if current_step == 1 and subject:
            original_subject = subject

        # Update enrollment
        await sequences_dao.advance_enrollment_step(
            enrollment_id=enrollment.id,
            current_step=next_step,
            next_step_at=next_step_at,
            last_sent_at=now if record_send else enrollment.last_sent_at,
            original_subject=original_subject,
        )

        app_logger.info(
            f"Advanced enrollment {enrollment.id} to step {next_step}/{total_steps}, "
            f"record_send={record_send}, past_last_step={is_past_last_step}"
        )

        return {
            "status": "advanced",
            "current_step": next_step,
            "total_steps": total_steps,
            "next_step_at": next_step_at.isoformat(),
            "is_past_last_step": is_past_last_step,
        }

    async def _exit_with_engagement(
        self,
        enrollment: SequenceEnrollment,
        sequence: CompanySequence,
        contact_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Exit sequence due to contact response.

        Handles:
        - Clearing any pending draft
        - Setting enrollment status to ENGAGED
        - Setting contact relationship is_engaged=True
        - Creating notification for user
        """
        now = datetime.utcnow()

        # Clear draft if present and update pending count
        if enrollment.status == EnrollmentStatus.DRAFT_PENDING:
            await sequences_dao.clear_enrollment_draft(enrollment.id)
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)
            app_logger.info(
                f"Cleared pending draft for enrollment {enrollment.id} due to response"
            )

        # Mark as ENGAGED and increment completed count
        await sequences_dao.complete_enrollment(enrollment.id, now, status="engaged")
        await sequences_dao.increment_completed_count(sequence.id, 1)

        # Mark contact as engaged
        await contact_relationships_dao.set_engaged(
            sequence.user_id, enrollment.contact_id, True
        )

        # Create notification
        contact_name = "A contact"
        if contact_info:
            first = contact_info.get("first_name", "")
            last = contact_info.get("last_name", "")
            contact_name = f"{first} {last}".strip() or "A contact"

        company_name = contact_info.get("company_name", "") if contact_info else ""
        title = f"{contact_name} replied!"
        message = f"{contact_name} responded to your outreach"
        if company_name:
            message = f"{contact_name} from {company_name} responded to your outreach"

        await notifications_dao.create(
            user_id=sequence.user_id,
            notification_type="contact_responded",
            title=title,
            message=message,
            company_id=sequence.company_id,
            metadata={
                "contact_id": enrollment.contact_id,
                "enrollment_id": enrollment.id,
            },
        )

        app_logger.info(
            f"Enrollment {enrollment.id} marked as ENGAGED, "
            f"notification created for user {sequence.user_id}"
        )

        return {
            "status": "engaged",
            "reason": "response_received",
            "is_engaged": True,
        }

    async def handle_send_for_enrolled_contact(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
        sent_subject: str,
    ) -> None:
        """
        Handle sequence enrollment after an email is sent to a contact.

        Called by API layer after MessageManager.send_message() succeeds.

        If enrollment is DRAFT_PENDING, auto-advances to next step.
        Other statuses are ignored.

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            sent_subject: Email subject (for thread tracking on first send)
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            return

        enrollment = await sequences_dao.get_enrollment_for_contact(
            sequence.id, contact_id
        )
        if not enrollment:
            return

        # DRAFT_PENDING: Auto-advance (user sent the expected draft)
        if enrollment.status == EnrollmentStatus.DRAFT_PENDING:
            await self.advance_enrollment(
                enrollment_id=enrollment.id,
                reason=AdvanceReason.DRAFT_SENT,
                sent_subject=sent_subject,
            )
            app_logger.info(
                f"Auto-advanced enrollment {enrollment.id} after send (DRAFT_PENDING)"
            )

    async def get_enrollment(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get enrollment with contact details and draft content."""
        from melting.core.outreach.message_manager import message_manager

        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            return None

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            return None

        contact = await contacts_dao.get_by_id(enrollment.contact_id)

        # Get draft content from messages table if present
        draft = None
        if enrollment.draft_message_id:
            draft = await message_manager.get_message(user_id, enrollment.draft_message_id)

        return {
            **enrollment.model_dump(),
            "contact": contact if contact else None,
            "step_info": sequence.steps[enrollment.current_step - 1].model_dump()
            if enrollment.current_step <= len(sequence.steps)
            else None,
            "draft": draft.model_dump() if draft else None,
        }

    # ==========================================================================
    # Enrollment Draft Management
    # ==========================================================================

    async def update_enrollment_draft(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
        subject: str,
        body: str,
    ) -> bool:
        """
        Update draft content for an enrollment.

        Args:
            user_id: The user ID
            company_id: The company ID
            enrollment_id: The enrollment ID
            subject: New subject
            body: New body

        Returns:
            True if updated successfully
        """
        from melting.core.outreach.message_manager import message_manager

        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        if not enrollment.draft_message_id:
            raise ValidationException("No draft to update")

        # Update the message draft directly
        await message_manager.update_draft(
            user_id=user_id,
            message_id=enrollment.draft_message_id,
            data={"subject": subject, "body_text": body},
        )

        app_logger.info(f"Updated draft for enrollment {enrollment_id}")
        return True

    async def regenerate_enrollment_draft(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> Dict[str, Any]:
        """
        Regenerate the draft for an enrollment.

        Args:
            user_id: The user ID
            company_id: The company ID
            enrollment_id: The enrollment ID

        Returns:
            Regenerated draft content
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        # If was draft_pending, decrement count
        if enrollment.status == EnrollmentStatus.DRAFT_PENDING:
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)

        # Clear existing draft and set status to active
        await sequences_dao.clear_enrollment_draft(enrollment_id)
        await sequences_dao.update_enrollment_status(
            enrollment_id, EnrollmentStatus.ACTIVE.value
        )

        # Regenerate draft
        draft = await self.generate_draft_for_enrollment(enrollment_id)

        if not draft:
            raise ValidationException("Failed to regenerate draft")

        app_logger.info(f"Regenerated draft for enrollment {enrollment_id}")

        return {
            "status": "regenerated",
            "draft": draft,
        }

    # ==========================================================================
    # Notifications (badge counts for UI)
    # ==========================================================================

    async def get_notification_counts(self, user_id: str) -> Dict[str, int]:
        """
        Get notification counts for UI badges.

        Returns:
            Counts for pending drafts.
        """
        pending_drafts = await sequences_dao.count_pending_drafts_for_user(user_id)

        return {
            "pending_drafts": pending_drafts,
        }

    async def get_notification_counts_by_company(
        self, user_id: str
    ) -> Dict[str, Dict[str, int]]:
        """
        Get notification counts grouped by company_id.

        Returns:
            Dict mapping company_id to counts: {
                "company-uuid": {"pending_drafts": 5, "total": 5},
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
                "total": count,
            }
            for company_id, count in by_company.items()
        }

    # maybe dead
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
                "enrolled_at": draft["enrolled_at"],
            })

        return [
            {"company_id": cid, "drafts": d}
            for cid, d in by_company.items()
        ]

    # ==========================================================================
    # Validation
    # ==========================================================================

    def _validate_steps(self, steps: List[SequenceStep]) -> None:
        """Validate step configuration."""
        if len(steps) < 1:
            raise ValidationException("Sequence must have at least 1 step")
        if len(steps) > 5:
            raise ValidationException("Sequence cannot have more than 5 steps")

        for i, step in enumerate(steps):
            if step.step_number != i + 1:
                raise ValidationException(f"Invalid step number at position {i}")
            if i > 0 and step.delay_days < 1:
                raise ValidationException(
                    f"Step {i + 1} must have at least 1 day delay"
                )

    # ==========================================================================
    # Draft Generation (merged from SequenceExecutor)
    # ==========================================================================

    async def generate_draft_for_enrollment(
        self,
        enrollment_id: str,
    ) -> Optional[Dict[str, str]]:
        """
        Generate a draft for an enrollment using step templates.

        Args:
            enrollment_id: The enrollment ID

        Returns:
            Draft content (subject, body) or None if skipped
        """
        from melting.core.outreach.message_manager import message_manager
        from melting.core.outreach.template_renderer import template_renderer

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment:
            app_logger.warning(f"Enrollment not found: {enrollment_id}")
            return None

        sequence = await sequences_dao.get_sequence_by_id(enrollment.sequence_id)
        if not sequence or sequence.status != SequenceStatus.ACTIVE:
            app_logger.debug(
                f"Sequence not found or not active for enrollment {enrollment_id}"
            )
            return None

        # Past last step = in response window, no draft needed
        if enrollment.current_step > len(sequence.steps):
            app_logger.debug(
                f"Enrollment {enrollment_id} past last step, waiting for response window"
            )
            return None

        step = sequence.steps[enrollment.current_step - 1]

        # Get context
        contact = await contacts_dao.get_by_id(enrollment.contact_id)
        company = await companies_dao.get_by_id(sequence.company_id)
        user = await users_dao.get_by_id(sequence.user_id)
        user_context = await users_dao.get_user_context(sequence.user_id)

        if not contact or not company or not user:
            app_logger.warning(
                f"Missing context for enrollment {enrollment.id}: "
                f"contact={bool(contact)}, company={bool(company)}, user={bool(user)}"
            )
            return None

        # Get templates - prefer user template, fallback to inline
        if step.template_id:
            template = await templates_dao.get_by_id(step.template_id)
            if not template:
                app_logger.warning(f"Template {step.template_id} not found")
                return None
            subject_template = template.subject_template
            body_template = template.body_template
        else:
            subject_template = step.subject_template
            body_template = step.body_template

        # Build variables and render
        variables = template_renderer.build_variables_from_data(
            user=user,
            user_context=user_context,
            contact=contact,
            company=company,
            include_underscore_notation=True,
        )
        original_subject = (
            enrollment.original_subject
            if enrollment.original_subject
            else f"Interested in {company.name}"
        )
        variables["original_subject"] = original_subject

        # Render subject and body
        subject = await template_renderer.render(subject_template, variables)
        body = await template_renderer.render(body_template, variables)

        # Create draft via message_manager
        result = await message_manager.create_draft(
            user_id=sequence.user_id,
            company_id=sequence.company_id,
            contact_id=enrollment.contact_id,
            subject=subject,
            body=body,
            message_type="cold_outreach",
            create_new=False,  # upsert
        )

        # Link draft to enrollment
        await sequences_dao.update_enrollment_draft(
            enrollment_id=enrollment.id,
            draft_message_id=result["draft"]["id"],
            status=EnrollmentStatus.DRAFT_PENDING.value,
        )

        if result["action"] == "created":
            await sequences_dao.increment_pending_draft_count(sequence.id, 1)

        app_logger.info(
            f"Generated draft for enrollment {enrollment.id}, step {step.step_number}"
        )

        return {"subject": subject, "body": body}

    async def auto_exhaust_expired_enrollments(
        self, limit: int = 100
    ) -> Dict[str, Any]:
        """
        Mark enrollments as EXHAUSTED after their final response window expires.

        Called by scheduler after inbox scan but before draft generation.
        Finds AWAITING_RESPONSE enrollments that:
        - Are past their last step (current_step > total steps)
        - Have expired next_step_at (response window passed)
        - Contact has not engaged (is_engaged = FALSE)

        Returns:
            Stats dict: {"exhausted": N, "errors": N}
        """
        app_logger.info("Checking for enrollments past response window")

        # Get enrollments past their response window
        enrollments = await sequences_dao.get_enrollments_past_response_window(limit)

        exhausted = 0
        errors = 0

        for enrollment_data in enrollments:
            try:
                # Parse steps to get total count
                steps = enrollment_data["steps"]
                if isinstance(steps, str):
                    steps = json.loads(steps)
                total_steps = len(steps)
                current_step = enrollment_data["current_step"]

                # Only exhaust if past the last step
                # (On last step but not sent yet = waiting for draft, not exhausted)
                if current_step > total_steps:
                    enrollment_id = str(enrollment_data["enrollment_id"])
                    sequence_id = str(enrollment_data["sequence_id"])

                    await sequences_dao.complete_enrollment(
                        enrollment_id=enrollment_id,
                        completed_at=datetime.utcnow(),
                        status="exhausted",
                    )
                    await sequences_dao.increment_completed_count(sequence_id, 1)

                    app_logger.info(
                        f"Auto-exhausted enrollment {enrollment_id} "
                        f"(step {current_step}/{total_steps}, no response)"
                    )
                    exhausted += 1

            except Exception as e:
                app_logger.error(
                    f"Error exhausting enrollment {enrollment_data.get('enrollment_id')}: {e}"
                )
                errors += 1

        app_logger.info(
            f"Auto-exhaust complete: {exhausted} exhausted, {errors} errors"
        )

        return {
            "exhausted": exhausted,
            "errors": errors,
        }

    async def process_pending_enrollments(self, limit: int = 100) -> Dict[str, Any]:
        """
        Process all pending enrollments: exhaust expired, generate drafts.

        Called by scheduler after inbox scanning.

        Args:
            limit: Maximum number of enrollments to process

        Returns:
            Stats dict with generated, skipped, errors, exhausted counts
        """
        # 1. Auto-exhaust expired enrollments
        exhaust_stats = await self.auto_exhaust_expired_enrollments(limit)

        # 2. Find enrollments ready for draft
        enrollments = await sequences_dao.get_enrollments_ready_for_draft(limit)

        app_logger.info(f"Found {len(enrollments)} enrollments ready for draft")

        generated = 0
        errors = 0
        skipped = 0

        for enrollment in enrollments:
            try:
                result = await self.generate_draft_for_enrollment(enrollment.id)
                if result:
                    generated += 1
                else:
                    skipped += 1
            except Exception as e:
                app_logger.error(
                    f"Error generating draft for enrollment {enrollment.id}: {e}"
                )
                await self._handle_generation_error(enrollment, str(e))
                errors += 1

        app_logger.info(
            f"Processed enrollments: {generated} generated, {skipped} skipped, {errors} errors"
        )

        return {
            "generated": generated,
            "skipped": skipped,
            "errors": errors,
            "exhausted": exhaust_stats["exhausted"],
        }

    async def _handle_generation_error(
        self,
        enrollment: SequenceEnrollment,
        error_message: str,
    ) -> None:
        """Handle error during draft generation."""
        new_count = enrollment.error_count + 1

        if new_count >= 3:
            # Mark as error after too many failures
            await sequences_dao.set_enrollment_error(enrollment.id, error_message)
            app_logger.warning(
                f"Enrollment {enrollment.id} marked as error after {new_count} failures"
            )
        else:
            # Just increment error count, will retry next run
            await sequences_dao.set_enrollment_error(enrollment.id, error_message)


# Singleton instance
sequence_manager = SequenceManager()
