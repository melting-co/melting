"""DAO for company_sequences and sequence_enrollments tables."""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import (
    CompanySequence,
    SequenceEnrollment,
    SequenceStep,
)
from melting.core.utils.jsonb_utils import to_jsonb


class SequencesDAO(BaseDAO):
    """Data access for sequences and enrollments."""

    # =========================================================================
    # Company Sequences
    # =========================================================================

    async def get_sequence_by_id(self, sequence_id: str) -> Optional[CompanySequence]:
        """Get a sequence by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM company_sequences WHERE id = $1
                """,
                sequence_id,
            )
            return self._row_to_sequence(row) if row else None

        return await self._execute_query(query, "Failed to get sequence")

    async def get_sequence_for_company(
        self, user_id: str, company_id: str
    ) -> Optional[CompanySequence]:
        """Get the sequence for a user+company (only one exists)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM company_sequences
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id,
                company_id,
            )
            return self._row_to_sequence(row) if row else None

        return await self._execute_query(query, "Failed to get sequence for company")

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        template_type: str,
        personalization_level: str,
        steps: List[Dict[str, Any]],
    ) -> CompanySequence:
        """Create a new sequence."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO company_sequences
                    (user_id, company_id, name, template_type, personalization_level, steps)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING *
                """,
                user_id,
                company_id,
                name,
                template_type,
                personalization_level,
                to_jsonb(steps),
            )
            return self._row_to_sequence(row)

        return await self._execute_query(query, "Failed to create sequence")

    async def update_sequence_status(
        self, sequence_id: str, status: str
    ) -> CompanySequence:
        """Set status to draft/active/paused/exited."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE company_sequences
                SET status = $1, updated_at = NOW()
                WHERE id = $2
                RETURNING *
                """,
                status,
                sequence_id,
            )
            return self._row_to_sequence(row)

        return await self._execute_query(query, "Failed to update sequence status")

    async def update_sequence_steps(
        self, sequence_id: str, steps: List[Dict[str, Any]]
    ) -> CompanySequence:
        """Replace the step definitions (delay_days, email_type, etc)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE company_sequences
                SET steps = $1, updated_at = NOW()
                WHERE id = $2
                RETURNING *
                """,
                to_jsonb(steps),
                sequence_id,
            )
            return self._row_to_sequence(row)

        return await self._execute_query(query, "Failed to update sequence steps")

    async def update_sequence_personalization(
        self, sequence_id: str, personalization_level: str
    ) -> CompanySequence:
        """Set how much AI personalization to apply: full/light/templates_only."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE company_sequences
                SET personalization_level = $1, updated_at = NOW()
                WHERE id = $2
                RETURNING *
                """,
                personalization_level,
                sequence_id,
            )
            return self._row_to_sequence(row)

        return await self._execute_query(
            query, "Failed to update sequence personalization"
        )

    async def update_sequence_name(
        self, sequence_id: str, name: str
    ) -> CompanySequence:
        """Set user-facing display name for the sequence."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE company_sequences
                SET name = $1, updated_at = NOW()
                WHERE id = $2
                RETURNING *
                """,
                name,
                sequence_id,
            )
            return self._row_to_sequence(row)

        return await self._execute_query(query, "Failed to update sequence name")

    async def delete_sequence(self, sequence_id: str) -> bool:
        """Delete a sequence (cascades to enrollments)."""

        async def query(conn):
            result = await conn.execute(
                "DELETE FROM company_sequences WHERE id = $1",
                sequence_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete sequence")

    async def get_active_sequences_for_user(
        self, user_id: str
    ) -> List[CompanySequence]:
        """Get all active sequences for a user."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM company_sequences
                WHERE user_id = $1 AND status = 'active'
                ORDER BY updated_at DESC
                """,
                user_id,
            )
            return [self._row_to_sequence(row) for row in rows]

        return await self._execute_query(query, "Failed to get active sequences")

    async def increment_enrolled_count(
        self, sequence_id: str, delta: int = 1
    ) -> None:
        """Adjust enrolled_count stat by delta (positive or negative)."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE company_sequences
                SET enrolled_count = enrolled_count + $1, updated_at = NOW()
                WHERE id = $2
                """,
                delta,
                sequence_id,
            )

        await self._execute_query(query, "Failed to update enrolled count")

    async def increment_completed_count(
        self, sequence_id: str, delta: int = 1
    ) -> None:
        """Adjust completed_count stat by delta."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE company_sequences
                SET completed_count = completed_count + $1, updated_at = NOW()
                WHERE id = $2
                """,
                delta,
                sequence_id,
            )

        await self._execute_query(query, "Failed to update completed count")

    async def increment_responded_count(
        self, sequence_id: str, delta: int = 1
    ) -> None:
        """Adjust responded_count stat by delta."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE company_sequences
                SET responded_count = responded_count + $1, updated_at = NOW()
                WHERE id = $2
                """,
                delta,
                sequence_id,
            )

        await self._execute_query(query, "Failed to update responded count")

    async def increment_pending_draft_count(
        self, sequence_id: str, delta: int = 1
    ) -> None:
        """Adjust pending_draft_count stat by delta."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE company_sequences
                SET pending_draft_count = pending_draft_count + $1, updated_at = NOW()
                WHERE id = $2
                """,
                delta,
                sequence_id,
            )

        await self._execute_query(query, "Failed to update pending draft count")

    # =========================================================================
    # Sequence Enrollments
    # =========================================================================

    async def get_enrollment_by_id(
        self, enrollment_id: str
    ) -> Optional[SequenceEnrollment]:
        """Get an enrollment by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM sequence_enrollments WHERE id = $1",
                enrollment_id,
            )
            return self._row_to_enrollment(row) if row else None

        return await self._execute_query(query, "Failed to get enrollment")

    async def get_enrollments_for_sequence(
        self, sequence_id: str
    ) -> List[SequenceEnrollment]:
        """Get all enrollments for a sequence."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM sequence_enrollments
                WHERE sequence_id = $1
                ORDER BY enrolled_at ASC
                """,
                sequence_id,
            )
            return [self._row_to_enrollment(row) for row in rows]

        return await self._execute_query(query, "Failed to get enrollments")

    async def get_enrollment_for_contact(
        self, sequence_id: str, contact_id: str
    ) -> Optional[SequenceEnrollment]:
        """Get enrollment for a specific contact in a sequence."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM sequence_enrollments
                WHERE sequence_id = $1 AND contact_id = $2
                """,
                sequence_id,
                contact_id,
            )
            return self._row_to_enrollment(row) if row else None

        return await self._execute_query(query, "Failed to get enrollment for contact")

    async def create_enrollment(
        self,
        sequence_id: str,
        contact_id: str,
        next_step_at: Optional[datetime] = None,
    ) -> SequenceEnrollment:
        """Create a new enrollment."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO sequence_enrollments
                    (sequence_id, contact_id, next_step_at)
                VALUES ($1, $2, $3)
                RETURNING *
                """,
                sequence_id,
                contact_id,
                next_step_at,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to create enrollment")

    async def update_enrollment_status(
        self, enrollment_id: str, status: str
    ) -> SequenceEnrollment:
        """Set status (active/draft_pending/paused/exited/bounced/error)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET status = $1
                WHERE id = $2
                RETURNING *
                """,
                status,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to update enrollment status")

    async def update_enrollment_draft(
        self,
        enrollment_id: str,
        draft_message_id: str,
        status: str = "draft_pending",
    ) -> SequenceEnrollment:
        """Link a draft message to an enrollment."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET draft_message_id = $1,
                    status = $2
                WHERE id = $3
                RETURNING *
                """,
                draft_message_id,
                status,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to update enrollment draft")

    async def clear_enrollment_draft(
        self, enrollment_id: str
    ) -> SequenceEnrollment:
        """Clear draft reference after sending (message draft is kept)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET draft_message_id = NULL
                WHERE id = $1
                RETURNING *
                """,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to clear enrollment draft")

    async def advance_enrollment_step(
        self,
        enrollment_id: str,
        current_step: int,
        next_step_at: Optional[datetime],
        last_sent_at: datetime,
        original_subject: Optional[str] = None,
    ) -> SequenceEnrollment:
        """Advance enrollment to next step after sending. Sets status to AWAITING_RESPONSE."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET current_step = $1,
                    next_step_at = $2,
                    last_sent_at = $3,
                    original_subject = COALESCE($4, original_subject),
                    status = 'awaiting_response'
                WHERE id = $5
                RETURNING *
                """,
                current_step,
                next_step_at,
                last_sent_at,
                original_subject,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to advance enrollment step")

    async def complete_enrollment(
        self,
        enrollment_id: str,
        completed_at: datetime,
        status: str = "exhausted",
    ) -> SequenceEnrollment:
        """
        Mark enrollment as completed (ENGAGED or EXHAUSTED).

        Args:
            enrollment_id: Enrollment UUID
            completed_at: Completion timestamp
            status: 'engaged' (contact replied) or 'exhausted' (no response)
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET status = $1,
                    completed_at = $2,
                    next_step_at = NULL
                WHERE id = $3
                RETURNING *
                """,
                status,
                completed_at,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to complete enrollment")

    async def set_enrollment_error(
        self, enrollment_id: str, error_message: str
    ) -> SequenceEnrollment:
        """Record an error on enrollment and increment error count."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE sequence_enrollments
                SET status = 'error',
                    error_message = $1,
                    error_count = error_count + 1
                WHERE id = $2
                RETURNING *
                """,
                error_message,
                enrollment_id,
            )
            return self._row_to_enrollment(row)

        return await self._execute_query(query, "Failed to set enrollment error")

    async def delete_enrollment(self, enrollment_id: str) -> bool:
        """Delete an enrollment."""

        async def query(conn):
            result = await conn.execute(
                "DELETE FROM sequence_enrollments WHERE id = $1",
                enrollment_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete enrollment")

    async def get_enrollments_ready_for_draft(
        self, limit: int = 100
    ) -> List[SequenceEnrollment]:
        """Find enrollments where next_step_at has passed and no draft exists yet."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM sequence_enrollments
                WHERE status = 'active'
                  AND next_step_at <= NOW()
                  AND draft_message_id IS NULL
                ORDER BY next_step_at ASC
                LIMIT $1
                """,
                limit,
            )
            return [self._row_to_enrollment(row) for row in rows]

        return await self._execute_query(query, "Failed to get enrollments for draft")

    async def get_active_enrollments_for_user(
        self, user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all active/draft_pending enrollments for a user with contact info.

        Used by inbox monitoring to find contacts to check for responses.

        Args:
            user_id: User UUID

        Returns:
            List of enrollment dicts with contact email, name, company info
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    e.id as enrollment_id,
                    e.sequence_id,
                    e.contact_id,
                    e.status as enrollment_status,
                    e.current_step,
                    s.company_id,
                    s.user_id,
                    c.first_name,
                    c.last_name,
                    c.email as contact_email,
                    comp.name as company_name
                FROM sequence_enrollments e
                JOIN company_sequences s ON e.sequence_id = s.id
                JOIN contacts c ON e.contact_id = c.id
                LEFT JOIN companies comp ON s.company_id = comp.id
                WHERE s.user_id = $1
                  AND e.status IN ('active', 'draft_pending')
                ORDER BY e.enrolled_at DESC
                """,
                user_id,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to get active enrollments for user"
        )

    async def get_pending_drafts_for_user(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all pending drafts for a user (with sequence and contact info)."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    e.*,
                    s.company_id,
                    s.name as sequence_name,
                    c.first_name as contact_first_name,
                    c.last_name as contact_last_name,
                    c.email as contact_email
                FROM sequence_enrollments e
                JOIN company_sequences s ON e.sequence_id = s.id
                JOIN contacts c ON e.contact_id = c.id
                WHERE s.user_id = $1
                  AND e.status = 'draft_pending'
                ORDER BY e.enrolled_at ASC
                """,
                user_id,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get pending drafts")

    async def count_pending_drafts_for_user(self, user_id: str) -> int:
        """Count pending drafts for notification badge."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT COUNT(*) as count
                FROM sequence_enrollments e
                JOIN company_sequences s ON e.sequence_id = s.id
                WHERE s.user_id = $1 AND e.status = 'draft_pending'
                """,
                user_id,
            )
            return row["count"]

        return await self._execute_query(query, "Failed to count pending drafts")

    async def get_users_with_pending_drafts(self) -> List[Dict[str, Any]]:
        """
        Get all users who have pending drafts.

        Used for sending daily digest emails.

        Returns:
            List of user info dicts with user_id, email, first_name
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT DISTINCT u.id as user_id, u.email, u.first_name
                FROM users u
                JOIN company_sequences cs ON cs.user_id = u.id
                JOIN sequence_enrollments se ON se.sequence_id = cs.id
                WHERE se.status = 'draft_pending'
                """
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get users with pending drafts")

    async def get_awaiting_response_enrollments(
        self, sequence_id: str
    ) -> List[SequenceEnrollment]:
        """Get enrollments with AWAITING_RESPONSE status (sent message, waiting for reply)."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM sequence_enrollments
                WHERE sequence_id = $1
                  AND status = 'awaiting_response'
                ORDER BY last_sent_at DESC
                """,
                sequence_id,
            )
            return [self._row_to_enrollment(row) for row in rows]

        return await self._execute_query(
            query, "Failed to get awaiting response enrollments"
        )

    async def get_exhausted_enrollments(
        self, sequence_id: str, user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get exhausted enrollments (completed without response).

        Returns enrollment data with contact info for contacts with EXHAUSTED status.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    e.*,
                    c.first_name,
                    c.last_name,
                    c.email as contact_email,
                    c.title
                FROM sequence_enrollments e
                JOIN contacts c ON e.contact_id = c.id
                WHERE e.sequence_id = $1
                  AND e.status = 'exhausted'
                ORDER BY e.completed_at DESC
                """,
                sequence_id,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to get exhausted enrollments"
        )

    async def get_enrollments_past_response_window(
        self, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get AWAITING_RESPONSE enrollments past their final response window.

        Finds enrollments where:
        - status = 'awaiting_response'
        - next_step_at has passed (response window expired)
        - is_engaged = FALSE (safety check - no response detected)

        Used by scheduler to auto-mark as EXHAUSTED.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    e.id as enrollment_id,
                    e.sequence_id,
                    e.contact_id,
                    e.current_step,
                    s.user_id,
                    s.company_id,
                    s.steps,
                    COALESCE(cr.is_engaged, FALSE) as is_engaged
                FROM sequence_enrollments e
                JOIN company_sequences s ON e.sequence_id = s.id
                LEFT JOIN contact_relationships cr ON cr.contact_id = e.contact_id AND cr.user_id = s.user_id
                WHERE e.status = 'awaiting_response'
                  AND e.next_step_at IS NOT NULL
                  AND e.next_step_at <= NOW()
                  AND COALESCE(cr.is_engaged, FALSE) = FALSE
                ORDER BY e.next_step_at ASC
                LIMIT $1
                """,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to get enrollments past response window"
        )

    # =========================================================================
    # Helpers
    # =========================================================================

    def _row_to_sequence(self, row) -> CompanySequence:
        """Convert a database row to CompanySequence model."""
        steps_data = row["steps"]
        if isinstance(steps_data, str):
            steps_data = json.loads(steps_data)
        steps = [SequenceStep(**s) for s in steps_data]

        return CompanySequence(
            id=str(row["id"]),
            user_id=str(row["user_id"]),
            company_id=str(row["company_id"]),
            name=row["name"],
            template_type=row["template_type"],
            status=row["status"],
            personalization_level=row["personalization_level"],
            steps=steps,
            enrolled_count=row["enrolled_count"],
            completed_count=row["completed_count"],
            responded_count=row["responded_count"],
            pending_draft_count=row["pending_draft_count"],
            final_response_window_days=row["final_response_window_days"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_enrollment(self, row) -> SequenceEnrollment:
        """Convert a database row to SequenceEnrollment model."""
        context_used = row["context_used"]
        if isinstance(context_used, str):
            context_used = json.loads(context_used)

        hooks_used = row["hooks_used"]
        if isinstance(hooks_used, str):
            hooks_used = json.loads(hooks_used)

        draft_message_id = row["draft_message_id"]
        if draft_message_id:
            draft_message_id = str(draft_message_id)

        return SequenceEnrollment(
            id=str(row["id"]),
            sequence_id=str(row["sequence_id"]),
            contact_id=str(row["contact_id"]),
            current_step=row["current_step"],
            status=row["status"],
            draft_message_id=draft_message_id,
            original_subject=row["original_subject"],
            context_used=context_used,
            hooks_used=hooks_used,
            enrolled_at=row["enrolled_at"],
            next_step_at=row["next_step_at"],
            last_sent_at=row["last_sent_at"],
            completed_at=row["completed_at"],
            error_message=row["error_message"],
            error_count=row["error_count"],
        )


# Singleton instance
sequences_dao = SequencesDAO()
