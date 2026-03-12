"""
SequenceManager — sequence CRUD and enrollment state machine.

Pure state machine: only depends on contact_tracking_dao and outreach_messages_dao.
No imports from other managers or UsersDAO.
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.contacts import ContactTrackingResponse
from melting.core.models.sequences import (
    AdvanceResult,
    EnrollmentResult,
    SequenceResponse,
)
from melting.infra.logging import app_logger


class SequenceManager:
    """Sequence CRUD and enrollment state machine."""

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        steps: List[Dict[str, Any]],
        status: str = "draft",
    ) -> SequenceResponse:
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
        return SequenceResponse.from_sequence(sequence)

    async def get_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[SequenceResponse]:
        sequence = await contact_tracking_dao.get_sequence(user_id, company_id)
        if not sequence:
            return None
        return SequenceResponse.from_sequence(sequence)

    async def get_sequence_by_id(
        self,
        sequence_id: str,
        user_id: str,
    ) -> Optional[SequenceResponse]:
        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id, user_id)
        if not sequence:
            return None
        return SequenceResponse.from_sequence(sequence)

    async def update_sequence(
        self,
        sequence_id: str,
        user_id: str,
        name: Optional[str] = None,
        steps: Optional[List[Dict[str, Any]]] = None,
        status: Optional[str] = None,
    ) -> SequenceResponse:
        sequence = await contact_tracking_dao.update_sequence(
            sequence_id=sequence_id,
            user_id=user_id,
            name=name,
            steps=steps,
            status=status,
        )

        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        app_logger.info(f"Sequence updated: {sequence_id}")
        return SequenceResponse.from_sequence(sequence)

    async def delete_sequence(
        self,
        sequence_id: str,
        user_id: str,
    ) -> bool:
        result = await contact_tracking_dao.delete_sequence(sequence_id, user_id)
        if result:
            app_logger.info(f"Sequence deleted: {sequence_id}")
        return result

    async def get_enrolled_contacts(
        self,
        sequence_id: str,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        return await contact_tracking_dao.get_enrolled_contacts(sequence_id, user_id)

    async def get_contacts_ready_for_next_step(self) -> List[Dict[str, Any]]:
        return await contact_tracking_dao.get_contacts_ready_for_next_step()

    async def enroll_contact(
        self,
        user_id: str,
        contact_id: str,
        sequence_id: str,
        draft_message_id: str,
    ) -> EnrollmentResult:
        """Enroll contact in sequence. Returns step metadata for the caller to render."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        seq = await contact_tracking_dao.get_sequence_by_id(sequence_id, user_id)
        if not seq:
            raise ResourceNotFoundException("Sequence not found")
        if not seq.steps:
            raise ValidationException("Sequence has no steps")

        template_id = seq.steps[0].get("template_id")
        if not template_id:
            raise ValidationException("Step 1 has no template")

        updated = await contact_tracking_dao.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
            draft_message_id=draft_message_id,
        )

        app_logger.info(f"Contact enrolled: {contact_id} in sequence {sequence_id}")
        return EnrollmentResult(
            tracking=ContactTrackingResponse.from_tracking(updated),
            template_id=template_id,
            step_number=1,
        )

    async def unenroll_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        if tracking.draft_message_id:
            await outreach_messages_dao.delete(tracking.draft_message_id, user_id)

        updated = await contact_tracking_dao.unenroll_contact(user_id, contact_id)

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="unenrolled",
            title="Removed from sequence",
        )

        app_logger.info(f"Contact unenrolled: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def pause_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        if tracking.enrollment_status == "paused":
            raise ValidationException("Contact is already paused")

        updated = await contact_tracking_dao.pause_enrollment(user_id, contact_id)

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
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.enrollment_status != "paused":
            raise ValidationException("Contact is not paused")

        updated = await contact_tracking_dao.resume_enrollment(user_id, contact_id)

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_resumed",
            title="Sequence resumed",
        )

        app_logger.info(f"Contact enrollment resumed: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def advance_step(
        self,
        user_id: str,
        contact_id: str,
        next_step: int,
        draft_message_id: Optional[str] = None,
    ) -> AdvanceResult:
        """Advance contact to next step. Returns step metadata or marks exhausted."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        seq = await contact_tracking_dao.get_sequence_by_id(
            tracking.sequence_id, user_id
        )
        if not seq:
            raise ValidationException("Contact not enrolled in a sequence")

        total_steps = len(seq.steps)

        if next_step > total_steps:
            updated = await contact_tracking_dao.mark_exhausted(user_id, contact_id)
            app_logger.info(f"Sequence exhausted for contact: {contact_id}")
            return AdvanceResult(
                tracking=ContactTrackingResponse.from_tracking(updated),
                exhausted=True,
            )

        step_config = seq.steps[next_step - 1]
        template_id = step_config.get("template_id")
        if not template_id:
            raise ValidationException(f"Step {next_step} has no template")

        updated = await contact_tracking_dao.advance_step(
            user_id=user_id,
            contact_id=contact_id,
            new_step=next_step,
            draft_message_id=draft_message_id,
        )

        app_logger.info(f"Advanced to step {next_step} for contact: {contact_id}")
        return AdvanceResult(
            tracking=ContactTrackingResponse.from_tracking(updated),
            exhausted=False,
            template_id=template_id,
            step_number=next_step,
        )

    async def clear_enrollment(
        self,
        user_id: str,
        contact_id: str,
        terminal_status: Optional[str] = None,
    ) -> ContactTrackingResponse:
        """Clear enrollment state (e.g., on response). Preserves temperature."""
        updated = await contact_tracking_dao.clear_enrollment(
            user_id, contact_id, terminal_status=terminal_status
        )
        if not updated:
            raise ResourceNotFoundException("Contact not found")
        app_logger.info(f"Enrollment cleared for contact: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def mark_exhausted(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """Mark sequence as exhausted (all steps completed, no response)."""
        updated = await contact_tracking_dao.mark_exhausted(user_id, contact_id)
        if not updated:
            raise ResourceNotFoundException("Contact not found")

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_exhausted",
            title="Sequence completed (no response)",
        )

        app_logger.info(f"Sequence exhausted for contact: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)


sequence_manager = SequenceManager()
