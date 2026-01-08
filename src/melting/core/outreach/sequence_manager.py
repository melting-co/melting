"""Manager for sequence CRUD and enrollment operations."""

from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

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
from melting.core.dao.sequences_dao import sequences_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.sequence_templates import (
    apply_personalization_level,
    get_available_templates,
    get_template,
    get_template_steps,
)
from melting.core.utils.datetime_utils import add_business_days

# =============================================================================
# Request Models (API layer)
# =============================================================================


class CreateSequenceRequest(BaseModel):
    """Request to create a sequence."""

    template_type: SequenceTemplateType = SequenceTemplateType.STANDARD_OUTREACH
    personalization_level: PersonalizationLevel = PersonalizationLevel.LIGHT
    name: Optional[str] = None


class UpdateSequenceRequest(BaseModel):
    """Request to update sequence steps."""

    steps: List[SequenceStep]
    personalization_level: Optional[PersonalizationLevel] = None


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

        # Enrich enrollments with contact info and relationship data
        enriched_enrollments = []
        for e in enrollments:
            contact = contacts_map.get(e.contact_id)
            relationship = relationships.get(e.contact_id)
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
        request: CreateSequenceRequest,
    ) -> CompanySequence:
        """
        Create a new sequence for a company.

        Args:
            user_id: The user ID
            company_id: The company ID
            request: Creation request with template type and personalization level

        Returns:
            Created sequence
        """
        # Check if sequence already exists
        existing = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if existing:
            raise ValidationException("Sequence already exists for this company")

        # Get template
        template = get_template(request.template_type)
        steps = get_template_steps(request.template_type)

        # Apply personalization level
        steps = apply_personalization_level(steps, request.personalization_level)

        # Create sequence
        name = request.name or template["name"]
        sequence = await sequences_dao.create_sequence(
            user_id=user_id,
            company_id=company_id,
            name=name,
            template_type=request.template_type,
            personalization_level=request.personalization_level,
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
        Update sequence steps or personalization level.

        Args:
            user_id: The user ID
            company_id: The company ID
            request: Update request

        Returns:
            Updated sequence
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        updated = sequence

        # Validate and update steps
        if request.steps:
            self._validate_steps(request.steps)
            updated = await sequences_dao.update_sequence_steps(
                sequence.id, [s.model_dump() for s in request.steps]
            )

        if request.personalization_level:
            updated = await sequences_dao.update_sequence_personalization(
                sequence.id, request.personalization_level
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
        from melting.core.outreach.sequence_executor import sequence_executor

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
                    draft = await sequence_executor.generate_draft_for_enrollment(
                        enrollment.id
                    )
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

        If the sequence is active, automatically generates drafts for new enrollments
        so they appear in "Needs Action" immediately.

        Args:
            user_id: The user ID
            company_id: The company ID
            contact_ids: List of contact IDs to enroll

        Returns:
            Summary of enrollments
        """
        from melting.core.outreach.sequence_executor import sequence_executor

        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrolled = []
        already_enrolled = []
        errors = []
        drafts_generated = 0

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
                    draft = await sequence_executor.generate_draft_for_enrollment(
                        enrollment.id
                    )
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
            f"{len(already_enrolled)} already enrolled, {drafts_generated} drafts generated"
        )

        return {
            "enrolled": enrolled,
            "already_enrolled": already_enrolled,
            "errors": errors,
            "enrolled_count": len(enrolled),
            "drafts_generated": drafts_generated,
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
        """Resume a paused enrollment."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        if enrollment.status != EnrollmentStatus.PAUSED:
            raise ValidationException("Enrollment is not paused")

        # Calculate next step time
        step = sequence.steps[enrollment.current_step - 1]
        next_step_at = add_business_days(datetime.utcnow(), step.delay_days)

        updated = await sequences_dao.advance_enrollment_step(
            enrollment_id=enrollment_id,
            current_step=enrollment.current_step,
            next_step_at=next_step_at,
            last_sent_at=enrollment.last_sent_at or datetime.utcnow(),
        )

        return updated

    async def mark_enrollment_responded(
        self,
        enrollment_id: str,
        contact_info: dict | None = None,
    ) -> bool:
        """
        Mark an enrollment as engaged when contact replies.

        Called by inbox monitoring when a response is detected.
        Handles:
        - Clearing any pending draft
        - Updating sequence pending_draft_count
        - Setting enrollment status to COMPLETED (exits sequence)
        - Setting contact relationship is_engaged=True
        - Creating notification for user

        Args:
            enrollment_id: Enrollment UUID
            contact_info: Optional dict with contact details for notification
                          (first_name, last_name, company_name)

        Returns:
            True if enrollment was updated, False if not found
        """
        from datetime import datetime

        from melting.core.dao.notifications_dao import notifications_dao

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment:
            app_logger.warning(f"Enrollment not found for response: {enrollment_id}")
            return False

        # Get sequence to get user_id and company_id
        sequence = await sequences_dao.get_sequence_by_id(enrollment.sequence_id)
        if not sequence:
            app_logger.warning(f"Sequence not found for enrollment: {enrollment_id}")
            return False

        user_id = sequence.user_id
        company_id = sequence.company_id
        contact_id = enrollment.contact_id

        # If there was a pending draft, clear it and update count
        if enrollment.status == EnrollmentStatus.DRAFT_PENDING:
            await sequences_dao.clear_enrollment_draft(enrollment_id)
            await sequences_dao.increment_pending_draft_count(
                enrollment.sequence_id, -1
            )
            app_logger.info(
                f"Cleared pending draft for enrollment {enrollment_id} due to response"
            )

        # Mark as completed (exits sequence) and increment completed count
        await sequences_dao.complete_enrollment(enrollment_id, datetime.utcnow())
        await sequences_dao.increment_completed_count(enrollment.sequence_id, 1)

        # Mark contact as engaged in contact_relationships
        await contact_relationships_dao.set_engaged(user_id, contact_id, True)

        # Create notification for user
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
            user_id=user_id,
            notification_type="contact_responded",
            title=title,
            message=message,
            company_id=company_id,
            metadata={
                "contact_id": contact_id,
                "enrollment_id": enrollment_id,
            },
        )

        app_logger.info(
            f"Enrollment {enrollment_id} marked as engaged, "
            f"notification created for user {user_id}"
        )
        return True

    async def get_enrollment(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get enrollment with contact details, draft content, and response if responded."""
        from melting.core.dao.messages_dao import messages_dao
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

        # Get response message if enrollment status is responded
        response = None
        if enrollment.status == EnrollmentStatus.RESPONDED:
            # Get the latest received message from this contact
            received_messages = await messages_dao.get_user_messages(
                user_id=user_id,
                direction="received",
                contact_id=str(enrollment.contact_id),
                limit=1,
            )
            if received_messages:
                response = received_messages[0].model_dump()

        return {
            **enrollment.model_dump(),
            "contact": contact if contact else None,
            "step_info": sequence.steps[enrollment.current_step - 1].model_dump()
            if enrollment.current_step <= len(sequence.steps)
            else None,
            "draft": draft.model_dump() if draft else None,
            "response": response,
        }

    # ==========================================================================
    # Template Helpers
    # ==========================================================================

    def get_available_templates(self) -> List[Dict[str, Any]]:
        """Get list of available templates."""
        return get_available_templates()

    # ==========================================================================
    # Draft Management
    # ==========================================================================

    async def update_draft(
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

    async def advance_enrollment_after_external_send(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
        subject: str,
    ) -> bool:
        """
        Advance a sequence enrollment after an email was sent externally (e.g., via studio).

        If the contact is enrolled in a sequence with a pending draft, this advances
        the enrollment to the next step without re-sending the email.

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            subject: Email subject (used for thread tracking on first send)

        Returns:
            True if an enrollment was advanced, False otherwise
        """
        try:
            # Check if there's a sequence for this company
            sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
            if not sequence:
                return False

            # Check if contact is enrolled
            enrollment = await sequences_dao.get_enrollment_for_contact(
                sequence.id, contact_id
            )
            if not enrollment:
                return False

            # Only advance if there's a pending draft
            if enrollment.status != EnrollmentStatus.DRAFT_PENDING:
                return False

            app_logger.info(
                f"Advancing sequence enrollment {enrollment.id} after external send"
            )

            # Calculate next step
            current_step = enrollment.current_step
            next_step = current_step + 1
            is_last_step = next_step > len(sequence.steps)

            # Save original subject for Re: threading on first send
            original_subject = enrollment.original_subject
            if current_step == 1:
                original_subject = subject

            now = datetime.utcnow()

            if is_last_step:
                await sequences_dao.complete_enrollment(
                    enrollment_id=enrollment.id,
                    completed_at=now,
                )
                await sequences_dao.increment_completed_count(sequence.id, 1)
            else:
                next_step_def = sequence.steps[next_step - 1]
                next_step_at = add_business_days(now, next_step_def.delay_days)

                await sequences_dao.advance_enrollment_step(
                    enrollment_id=enrollment.id,
                    current_step=next_step,
                    next_step_at=next_step_at,
                    last_sent_at=now,
                    original_subject=original_subject,
                )

            # Clear draft and decrement pending count
            await sequences_dao.clear_enrollment_draft(enrollment.id)
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)

            app_logger.info(
                f"Advanced enrollment {enrollment.id} to step {next_step}, "
                f"completed={is_last_step}"
            )
            return True

        except Exception as e:
            # Log but don't fail - enrollment update is secondary to the send
            app_logger.error(
                f"Failed to advance sequence enrollment after external send: {e}"
            )
            return False

    async def skip_step(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> Dict[str, Any]:
        """
        Skip the current step and advance to next without sending.

        Args:
            user_id: The user ID
            company_id: The company ID
            enrollment_id: The enrollment ID

        Returns:
            Skip result with next_step info
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            raise ValidationException("Enrollment not found")

        # If had pending draft, decrement count
        if enrollment.status == EnrollmentStatus.DRAFT_PENDING:
            await sequences_dao.increment_pending_draft_count(sequence.id, -1)

        # Advance enrollment
        current_step = enrollment.current_step
        next_step = current_step + 1
        is_last_step = next_step > len(sequence.steps)

        now = datetime.utcnow()

        if is_last_step:
            await sequences_dao.complete_enrollment(
                enrollment_id=enrollment_id,
                completed_at=now,
            )
            await sequences_dao.increment_completed_count(sequence.id, 1)
        else:
            next_step_def = sequence.steps[next_step - 1]
            next_step_at = add_business_days(now, next_step_def.delay_days)

            await sequences_dao.advance_enrollment_step(
                enrollment_id=enrollment_id,
                current_step=next_step,
                next_step_at=next_step_at,
                last_sent_at=enrollment.last_sent_at if enrollment.last_sent_at else now,
            )

        # Clear any draft
        await sequences_dao.clear_enrollment_draft(enrollment_id)

        app_logger.info(f"Skipped step for enrollment {enrollment_id}")

        return {
            "status": "skipped",
            "next_step": next_step if not is_last_step else None,
            "completed": is_last_step,
        }

    async def regenerate_draft(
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
        from melting.core.outreach.sequence_executor import sequence_executor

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
        draft = await sequence_executor.generate_draft_for_enrollment(enrollment_id)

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


# Singleton instance
sequence_manager = SequenceManager()
