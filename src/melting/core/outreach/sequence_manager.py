"""Manager for sequence CRUD and enrollment operations."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.contacts_dao import contacts_dao
from melting.core.dao.sequences_dao import sequences_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.sequence_templates import (
    apply_personalization_level,
    get_available_templates,
    get_template,
    get_template_steps,
)
from melting.core.pursuit.models import (
    CompanySequence,
    CreateSequenceRequest,
    EnrollmentStatus,
    SequenceEnrollment,
    SequenceStatus,
    SequenceStep,
    UpdateSequenceRequest,
)
from melting.core.utils.datetime_utils import add_business_days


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

        Returns combined data for UI display.
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            return None

        enrollments = await sequences_dao.get_enrollments_for_sequence(sequence.id)

        # Enrich enrollments with contact info
        enriched_enrollments = []
        for e in enrollments:
            contact = await contacts_dao.get_by_id(e.contact_id)
            enriched_enrollments.append(
                {
                    **e.model_dump(),
                    "contact": {
                        "id": contact["id"] if contact else None,
                        "first_name": contact["first_name"] if contact else None,
                        "last_name": contact["last_name"] if contact else None,
                        "email": contact["email"] if contact else None,
                        "title": contact["title"] if contact else None,
                    }
                    if contact
                    else None,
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
    ) -> CompanySequence:
        """Activate a sequence (start generating drafts)."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        if sequence.status == SequenceStatus.ACTIVE:
            raise ValidationException("Sequence is already active")

        if sequence.enrolled_count == 0:
            raise ValidationException("Cannot activate sequence with no enrollments")

        # Calculate next_step_at for all active enrollments
        enrollments = await sequences_dao.get_enrollments_for_sequence(sequence.id)
        now = datetime.utcnow()

        for enrollment in enrollments:
            if enrollment.status == EnrollmentStatus.ACTIVE:
                step = sequence.steps[enrollment.current_step - 1]
                next_step_at = add_business_days(now, step.delay_days)
                await sequences_dao.advance_enrollment_step(
                    enrollment_id=enrollment.id,
                    current_step=enrollment.current_step,
                    next_step_at=next_step_at,
                    last_sent_at=enrollment.last_sent_at or now,
                )

        updated = await sequences_dao.update_sequence_status(
            sequence.id, SequenceStatus.ACTIVE
        )

        app_logger.info(f"Activated sequence {sequence.id}")

        return updated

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

        Args:
            user_id: The user ID
            company_id: The company ID
            contact_ids: List of contact IDs to enroll

        Returns:
            Summary of enrollments
        """
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            raise ValidationException("Sequence not found")

        enrolled = []
        already_enrolled = []
        errors = []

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
            await sequences_dao.create_enrollment(
                sequence_id=sequence.id,
                contact_id=contact_id,
                next_step_at=next_step_at,
            )
            enrolled.append(contact_id)

        # Update enrolled count
        if enrolled:
            await sequences_dao.increment_enrolled_count(sequence.id, len(enrolled))

        app_logger.info(
            f"Enrolled {len(enrolled)} contacts in sequence {sequence.id}, "
            f"{len(already_enrolled)} already enrolled"
        )

        return {
            "enrolled": enrolled,
            "already_enrolled": already_enrolled,
            "errors": errors,
            "enrolled_count": len(enrolled),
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

    async def get_enrollment(
        self,
        user_id: str,
        company_id: str,
        enrollment_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get enrollment with contact details."""
        sequence = await sequences_dao.get_sequence_for_company(user_id, company_id)
        if not sequence:
            return None

        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment or enrollment.sequence_id != sequence.id:
            return None

        contact = await contacts_dao.get_by_id(enrollment.contact_id)

        return {
            **enrollment.model_dump(),
            "contact": contact if contact else None,
            "step_info": sequence.steps[enrollment.current_step - 1].model_dump()
            if enrollment.current_step <= len(sequence.steps)
            else None,
        }

    # ==========================================================================
    # Template Helpers
    # ==========================================================================

    def get_available_templates(self) -> List[Dict[str, Any]]:
        """Get list of available templates."""
        return get_available_templates()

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
