"""
SequenceManager - V2

Manages outreach sequence entities (CRUD operations).

Sequences are company-scoped (one sequence per user+company). They define the steps
and timing for automated outreach campaigns.

Enrollment operations (enroll, unenroll, approve, advance) remain in
ContactRelationshipManager since they modify contact_tracking state.
"""

from typing import Any, Dict, List, Optional

from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.infra.logging import app_logger


class SequenceManager:
    """
    Business logic for outreach sequence entities.

    Handles:
    - Sequence CRUD (create, get, update, delete)
    - Sequence retrieval by ID
    - Enrolled contacts listing
    """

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

        Returns:
            Sequence dict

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

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Sequence dict or None if not found
        """
        sequence = await contact_tracking_dao.get_sequence(user_id, company_id)

        if not sequence:
            return None

        return self._sequence_to_dict(sequence)

    async def get_sequence_by_id(
        self,
        sequence_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get sequence by its ID.

        Args:
            sequence_id: Sequence UUID

        Returns:
            Sequence dict or None if not found
        """
        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id)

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

        Args:
            sequence_id: Sequence UUID
            user_id: User UUID (for authorization, not currently enforced)
            name: New sequence name
            steps: New steps configuration
            status: New status (draft/active/paused)

        Returns:
            Updated sequence dict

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

        Args:
            sequence_id: Sequence UUID
            user_id: User UUID (for authorization, not currently enforced)

        Returns:
            True if deleted, False if not found
        """
        result = await contact_tracking_dao.delete_sequence(sequence_id)

        if result:
            app_logger.info(f"Sequence deleted: {sequence_id}")

        return result

    async def get_enrolled_contacts(
        self,
        sequence_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts enrolled in a sequence.

        Args:
            sequence_id: Sequence UUID

        Returns:
            List of enrolled contact dicts with tracking info
        """
        return await contact_tracking_dao.get_enrolled_contacts(sequence_id)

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


# Singleton instance
sequence_manager = SequenceManager()
