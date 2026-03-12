"""
Contact Tracking DAO - manages user's contact tracking, sequences, and outreach.

V2 Redesign:
- contact_tracking: user's relationship with contacts (temperature) + enrollment state
- Two distinct concerns:
  1. Relationship state (temperature): cold/warm/hot - user-controlled
  2. Enrollment state (enrollment_status): draft_pending/awaiting_response/paused/NULL - system-controlled

Tables accessed:
- contact_tracking (user's relationship with contacts + enrollment state)
- sequences (outreach sequence definitions)
- contact_activities (contact outreach timeline events)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.contacts import ContactActivity, ContactTracking
from melting.core.models.sequences import Sequence
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict

# Valid temperature values
CONTACT_TEMPERATURES = {"cold", "warm", "hot"}

# Valid enrollment status values (NULL = not enrolled)
ENROLLMENT_STATUSES = {"draft_pending", "awaiting_response", "paused"}


class ContactTrackingDAO(BaseDAO):
    """Data access for user contact tracking and outreach."""

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
    ) -> ContactTracking:
        """
        Add contact to user's tracking.

        Uses upsert to handle race conditions.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_tracking (user_id, contact_id, notes)
                VALUES ($1, $2, $3)
                ON CONFLICT (user_id, contact_id) DO UPDATE SET
                    notes = COALESCE(EXCLUDED.notes, contact_tracking.notes),
                    updated_at = NOW()
                RETURNING *
                """,
                user_id,
                contact_id,
                notes,
            )
            return ContactTracking(**dict(row))

        return await self._execute_query(query, "Failed to track contact")

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """Remove contact from user's tracking."""

        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM contact_tracking
                WHERE user_id = $1 AND contact_id = $2
                """,
                user_id,
                contact_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack contact")

    async def update_tracking(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_starred: Optional[bool] = None,
        how_we_met: Optional[str] = None,
        can_refer_me: Optional[bool] = None,
    ) -> Optional[ContactTracking]:
        """Update contact tracking relationship fields."""

        async def query(conn):
            update_fields = []
            values = [user_id, contact_id]
            param_num = 3

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if tags is not None:
                update_fields.append(f"tags = ${param_num}")
                values.append(tags)
                param_num += 1

            if is_starred is not None:
                update_fields.append(f"is_starred = ${param_num}")
                values.append(is_starred)
                param_num += 1

            if how_we_met is not None:
                update_fields.append(f"how_we_met = ${param_num}")
                values.append(how_we_met)
                param_num += 1

            if can_refer_me is not None:
                update_fields.append(f"can_refer_me = ${param_num}")
                values.append(can_refer_me)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    """
                    SELECT * FROM contact_tracking
                    WHERE user_id = $1 AND contact_id = $2
                    """,
                    user_id,
                    contact_id,
                )
                return ContactTracking(**dict(row)) if row else None

            query_str = f"""
                UPDATE contact_tracking
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)  # noqa: SQL-safe - field names hardcoded above
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update contact tracking")

    async def update_temperature(
        self,
        user_id: str,
        contact_id: str,
        temperature: str,
    ) -> Optional[ContactTracking]:
        """Update contact relationship warmth (cold/warm/hot)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET temperature = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                temperature,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update contact temperature")

    async def increment_times_contacted(
        self,
        user_id: str,
        contact_id: str,
        gmail_thread_id: Optional[str] = None,
    ) -> Optional[ContactTracking]:
        """
        Atomically increment times_contacted and update last_contacted_at.
        If gmail_thread_id provided and not already in array, appends it.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET times_contacted = times_contacted + 1,
                    last_contacted_at = NOW(),
                    gmail_thread_ids = CASE
                        WHEN $3::text IS NULL THEN gmail_thread_ids
                        WHEN $3 = ANY(COALESCE(gmail_thread_ids, '{}')) THEN gmail_thread_ids
                        ELSE array_append(COALESCE(gmail_thread_ids, '{}'), $3)
                    END,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                gmail_thread_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to increment times contacted")

    async def clear_enrollment(
        self,
        user_id: str,
        contact_id: str,
        terminal_status: Optional[str] = None,
    ) -> Optional[ContactTracking]:
        """
        Clear enrollment fields (exit sequence without changing temperature or thread history).

        Args:
            terminal_status: Optional status to preserve (e.g., 'responded').
                           If None, enrollment_status is cleared to NULL.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET sequence_id = NULL,
                    enrollment_status = $3,
                    current_step = 0,
                    next_step_at = NULL,
                    draft_message_id = NULL,
                    error_message = NULL,
                    error_count = 0,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                terminal_status,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to clear enrollment")

    async def update_response_timestamp(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """Update last_response_at to now (called when contact responds)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET last_response_at = NOW(),
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update response timestamp")

    async def get_tracked_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """Get tracking record for a single contact."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM contact_tracking
                WHERE user_id = $1 AND contact_id = $2
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch contact tracking")

    async def get_tracked_contact_with_details(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get tracking record for a single contact with full contact details."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    ct.*,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    c.linkedin_url,
                    c.company_id,
                    co.name as company_name,
                    co.id as company_id
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                JOIN companies co ON co.id = c.company_id
                WHERE ct.user_id = $1 AND ct.contact_id = $2
                """,
                user_id,
                contact_id,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch tracked contact with details")

    async def get_tracked_contacts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        temperature: Optional[str] = None,
        is_enrolled: Optional[bool] = None,
        is_starred: Optional[bool] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Get tracked contacts with full contact details."""

        async def query(conn):
            conditions = ["ct.user_id = $1"]
            params = [user_id]
            param_idx = 2

            if company_id:
                conditions.append(f"c.company_id = ${param_idx}")
                params.append(company_id)
                param_idx += 1

            if temperature:
                conditions.append(f"ct.temperature = ${param_idx}")
                params.append(temperature)
                param_idx += 1

            if is_enrolled is not None:
                if is_enrolled:
                    conditions.append("ct.sequence_id IS NOT NULL")
                else:
                    conditions.append("ct.sequence_id IS NULL")

            if is_starred is not None:
                conditions.append(f"ct.is_starred = ${param_idx}")
                params.append(is_starred)
                param_idx += 1

            params.append(limit)

            rows = await conn.fetch(  # noqa: SQL-safe - conditions built from hardcoded strings
                f"""
                SELECT
                    ct.*,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    c.linkedin_url,
                    c.company_id,
                    co.name as company_name
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                JOIN companies co ON co.id = c.company_id
                WHERE {' AND '.join(conditions)}
                ORDER BY ct.updated_at DESC
                LIMIT ${param_idx}
                """,
                *params,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked contacts")

    async def get_temperature_counts(self, user_id: str) -> Dict[str, int]:
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT temperature, COUNT(*) as count
                FROM contact_tracking
                WHERE user_id = $1
                GROUP BY temperature
                """,
                user_id,
            )
            return {row["temperature"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to get temperature counts")

    async def get_contacts_ready_for_next_step(self) -> List[Dict[str, Any]]:
        """Get contacts where enrollment_status='awaiting_response' and next_step_at <= NOW()."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ct.*,
                    c.email,
                    c.first_name,
                    c.last_name
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                WHERE ct.enrollment_status = 'awaiting_response'
                  AND ct.next_step_at IS NOT NULL
                  AND ct.next_step_at <= NOW()
                ORDER BY ct.next_step_at ASC
                """
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get contacts ready for next step")

    async def get_pending_drafts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        contact_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get contacts with enrollment_status='draft_pending' for a user.

        Args:
            user_id: The user ID
            company_id: Optional company ID to filter drafts by
            contact_id: Optional contact ID to filter to a single contact

        Returns structured data matching frontend PendingDraft type:
        {
            id: draft message id,
            contact_id: contact uuid,
            contact: { first_name, last_name, email, title, company_name },
            sequence: { name, step, total_steps },
            subject, body, created_at
        }
        """

        async def query(conn):
            conditions = [
                "ct.user_id = $1",
                "ct.enrollment_status = 'draft_pending'",
                "m.id IS NOT NULL"  # Ensure draft message exists
            ]
            params: list = [user_id]

            if company_id:
                params.append(company_id)
                conditions.append(f"c.company_id = ${len(params)}")
            if contact_id:
                params.append(contact_id)
                conditions.append(f"ct.contact_id = ${len(params)}")

            where_clause = " AND ".join(conditions)

            rows = await conn.fetch(
                f"""
                SELECT
                    m.id,
                    m.subject,
                    m.body,
                    m.created_at,
                    ct.contact_id,
                    ct.current_step,
                    ct.sequence_id,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    co.name as company_name,
                    s.name as sequence_name,
                    s.steps as sequence_steps
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                JOIN companies co ON co.id = c.company_id
                LEFT JOIN outreach_messages m ON m.id = ct.draft_message_id
                LEFT JOIN sequences s ON s.id = ct.sequence_id
                WHERE {where_clause}
                ORDER BY ct.updated_at ASC
                """,
                *params,
            )

            # Transform to frontend-expected structure
            results = []
            for row in rows:
                row_dict = row_to_dict(row)
                # Parse steps JSONB to get total_steps
                steps = row_dict.get("sequence_steps") or []
                if isinstance(steps, str):
                    import json
                    steps = json.loads(steps)
                total_steps = len(steps) if steps else 3

                results.append({
                    "id": row_dict.get("id"),
                    "contact_id": row_dict.get("contact_id"),
                    "contact": {
                        "first_name": row_dict.get("first_name", ""),
                        "last_name": row_dict.get("last_name", ""),
                        "email": row_dict.get("email", ""),
                        "title": row_dict.get("title"),
                        "company_name": row_dict.get("company_name", ""),
                    },
                    "sequence": {
                        "name": row_dict.get("sequence_name", "Outreach"),
                        "step": row_dict.get("current_step", 1),
                        "total_steps": total_steps,
                    },
                    "subject": row_dict.get("subject", ""),
                    "body": row_dict.get("body", ""),
                    "created_at": row_dict.get("created_at"),
                })
            return results

        return await self._execute_query(query, "Failed to get pending drafts")

    async def get_contacts_needing_followup(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get contacts who have replied but we haven't responded yet.

        Finds contacts where last_response_at > last_contacted_at, meaning
        they sent us a message and we haven't replied since.

        Returns:
            List of contacts with contact details and last response info
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ct.contact_id,
                    ct.last_response_at,
                    ct.last_contacted_at,
                    ct.temperature,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    c.company_id,
                    co.name as company_name
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                LEFT JOIN companies co ON c.company_id = co.id
                WHERE ct.user_id = $1
                  AND ct.last_response_at IS NOT NULL
                  AND (ct.last_contacted_at IS NULL OR ct.last_response_at > ct.last_contacted_at)
                ORDER BY ct.last_response_at DESC
                """,
                user_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get contacts needing followup")

    # =========================================================================
    # SEQUENCES
    # =========================================================================

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        steps: List[Dict[str, Any]],
        status: str = "draft",
    ) -> Sequence:
        """Insert new outreach sequence with steps JSONB."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO sequences (user_id, company_id, name, status, steps)
                VALUES ($1, $2, $3, $4, $5::jsonb)
                RETURNING *
                """,
                user_id,
                company_id,
                name,
                status,
                dict_to_jsonb(steps),
            )
            return Sequence(**dict(row))

        return await self._execute_query(query, "Failed to create sequence")

    async def get_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[Sequence]:
        """Get sequence for a user+company (unique constraint)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM sequences
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id,
                company_id,
            )
            return Sequence(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch sequence")

    async def get_sequence_by_id(
        self, sequence_id: str, user_id: str
    ) -> Optional[Sequence]:
        """Fetch sequence record by UUID, validating user ownership."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM sequences WHERE id = $1 AND user_id = $2",
                sequence_id,
                user_id,
            )
            return Sequence(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch sequence by ID")

    async def update_sequence(
        self,
        sequence_id: str,
        user_id: str,
        status: Optional[str] = None,
        steps: Optional[List[Dict[str, Any]]] = None,
        name: Optional[str] = None,
    ) -> Optional[Sequence]:
        """Apply partial updates to sequence (status, steps, name), validating user ownership."""

        async def query(conn):
            update_fields = []
            values = [sequence_id, user_id]
            param_num = 3

            if status is not None:
                update_fields.append(f"status = ${param_num}")
                values.append(status)
                param_num += 1

            if steps is not None:
                update_fields.append(f"steps = ${param_num}::jsonb")
                values.append(dict_to_jsonb(steps))
                param_num += 1

            if name is not None:
                update_fields.append(f"name = ${param_num}")
                values.append(name)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    "SELECT * FROM sequences WHERE id = $1 AND user_id = $2",
                    sequence_id,
                    user_id,
                )
                return Sequence(**dict(row)) if row else None

            query_str = f"""
                UPDATE sequences
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1 AND user_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)  # noqa: SQL-safe - field names hardcoded above
            return Sequence(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update sequence")

    async def delete_sequence(self, sequence_id: str, user_id: str) -> bool:
        """Delete sequence after clearing all enrollments, validating user ownership."""

        async def transaction(conn):
            # First verify user owns the sequence
            row = await conn.fetchrow(
                "SELECT id FROM sequences WHERE id = $1 AND user_id = $2",
                sequence_id,
                user_id,
            )
            if not row:
                return False

            # Clear enrollment for all contacts in this sequence
            await conn.execute(
                """
                UPDATE contact_tracking
                SET sequence_id = NULL,
                    enrollment_status = NULL,
                    current_step = 0,
                    next_step_at = NULL,
                    draft_message_id = NULL,
                    error_message = NULL,
                    error_count = 0
                WHERE sequence_id = $1
                """,
                sequence_id,
            )
            # Then delete the sequence
            result = await conn.execute(
                "DELETE FROM sequences WHERE id = $1 AND user_id = $2",
                sequence_id,
                user_id,
            )
            return result == "DELETE 1"

        return await self._execute_in_transaction(transaction, "Failed to delete sequence")

    # =========================================================================
    # ENROLLMENT (updates status + sequence fields on contact_tracking)
    # =========================================================================

    async def enroll_contact(
        self,
        user_id: str,
        contact_id: str,
        sequence_id: str,
        draft_message_id: str,
    ) -> ContactTracking:
        """
        Enroll contact in sequence.

        Sets sequence_id, enrollment_status='draft_pending', current_step=1, draft_message_id.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET sequence_id = $3,
                    enrollment_status = 'draft_pending',
                    current_step = 1,
                    draft_message_id = $4,
                    error_message = NULL,
                    error_count = 0,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                sequence_id,
                draft_message_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to enroll contact")

    async def unenroll_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """
        Unenroll contact from sequence (manual removal).

        Sets enrollment_status to NULL (clean slate, no longer enrolled).
        Does NOT change temperature or gmail_thread_ids - those are relationship state.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET sequence_id = NULL,
                    enrollment_status = NULL,
                    current_step = 0,
                    next_step_at = NULL,
                    draft_message_id = NULL,
                    error_message = NULL,
                    error_count = 0,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to unenroll contact")

    async def clear_draft_pending_state(
        self,
        user_id: str,
        contact_id: str,
        message_id: str,
    ) -> None:
        """
        Clear draft_pending state when a sequence draft is deleted.

        Only clears if:
        - Currently in draft_pending state
        - The message_id matches draft_message_id (this is the sequence draft)

        If deleting an ad-hoc draft (not linked to enrollment), this is a no-op.
        """

        async def query(conn):
            await conn.execute(
                """
                UPDATE contact_tracking
                SET
                    enrollment_status = NULL,
                    draft_message_id = NULL,
                    updated_at = NOW()
                WHERE user_id = $1
                  AND contact_id = $2
                  AND enrollment_status = 'draft_pending'
                  AND draft_message_id = $3
                """,
                user_id,
                contact_id,
                message_id,
            )

        await self._execute_query(query, "Failed to clear draft pending state")

    async def advance_step(
        self,
        user_id: str,
        contact_id: str,
        new_step: int,
        draft_message_id: str,
    ) -> Optional[ContactTracking]:
        """
        Advance contact to next step after threshold passes.

        Sets enrollment_status='draft_pending', current_step=new_step, draft_message_id.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET enrollment_status = 'draft_pending',
                    current_step = $3,
                    draft_message_id = $4,
                    next_step_at = NULL,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                new_step,
                draft_message_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to advance step")

    async def mark_sent(
        self,
        user_id: str,
        contact_id: str,
        next_step_at: datetime,
        gmail_thread_id: Optional[str] = None,
    ) -> Optional[ContactTracking]:
        """
        Mark current step as sent and advance to next.

        Sets enrollment_status='awaiting_response', increments current_step
        and times_contacted, updates last_contacted_at, sets next_step_at,
        clears draft_message_id.
        If gmail_thread_id provided and not already in array, appends it.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET enrollment_status = 'awaiting_response',
                    current_step = current_step + 1,
                    times_contacted = times_contacted + 1,
                    last_contacted_at = NOW(),
                    next_step_at = $3,
                    draft_message_id = NULL,
                    gmail_thread_ids = CASE
                        WHEN $4::text IS NULL THEN gmail_thread_ids
                        WHEN $4 = ANY(COALESCE(gmail_thread_ids, '{}')) THEN gmail_thread_ids
                        ELSE array_append(COALESCE(gmail_thread_ids, '{}'), $4)
                    END,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                next_step_at,
                gmail_thread_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark sent")

    async def mark_exhausted(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """
        Mark contact as exhausted (sequence complete, no response).

        Clears all enrollment fields. Temperature stays cold (they never engaged).
        Does NOT clear gmail_thread_ids - that's conversation history.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET sequence_id = NULL,
                    enrollment_status = NULL,
                    current_step = 0,
                    next_step_at = NULL,
                    draft_message_id = NULL,
                    error_message = NULL,
                    error_count = 0,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark exhausted")

    async def pause_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """
        Pause contact's sequence enrollment.

        Sets enrollment_status='paused'. Preserves sequence_id, current_step, etc.
        Only works if contact is currently enrolled (sequence_id is not NULL).
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET enrollment_status = 'paused',
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                  AND sequence_id IS NOT NULL
                RETURNING *
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to pause enrollment")

    async def resume_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[ContactTracking]:
        """
        Resume contact's paused sequence enrollment.

        Sets enrollment_status back to 'awaiting_response' (or 'draft_pending' if has draft).
        Only works if contact is currently paused.
        """

        async def query(conn):
            # Check current state to determine resume status
            row = await conn.fetchrow(
                """
                UPDATE contact_tracking
                SET enrollment_status = CASE
                    WHEN draft_message_id IS NOT NULL THEN 'draft_pending'
                    ELSE 'awaiting_response'
                END,
                    updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                  AND enrollment_status = 'paused'
                RETURNING *
                """,
                user_id,
                contact_id,
            )
            return ContactTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to resume enrollment")

    async def get_enrolled_contacts(
        self,
        sequence_id: str,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Get contacts enrolled in a sequence, validating user ownership."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ct.*,
                    c.first_name,
                    c.last_name,
                    c.email
                FROM contact_tracking ct
                JOIN contacts c ON c.id = ct.contact_id
                JOIN sequences s ON s.id = ct.sequence_id
                WHERE ct.sequence_id = $1 AND s.user_id = $2
                ORDER BY ct.updated_at DESC
                """,
                sequence_id,
                user_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get enrolled contacts")

    # =========================================================================
    # CONTACT ACTIVITIES
    # =========================================================================

    async def create_activity(
        self,
        user_id: str,
        contact_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        occurred_at: Optional[datetime] = None,
        message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ContactActivity:
        """Create contact activity event."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_activities (
                    user_id, contact_id, message_id, activity_type,
                    title, notes, metadata, occurred_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, COALESCE($8, NOW()))
                RETURNING *
                """,
                user_id,
                contact_id,
                message_id,
                activity_type,
                title,
                notes,
                dict_to_jsonb(metadata),
                occurred_at,
            )
            return ContactActivity(**dict(row))

        return await self._execute_query(query, "Failed to create contact activity")

    async def get_activities(
        self,
        user_id: str,
        contact_id: str,
        limit: int = 50,
    ) -> List[ContactActivity]:
        """Get activity timeline for a contact."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM contact_activities
                WHERE user_id = $1 AND contact_id = $2
                ORDER BY occurred_at DESC
                LIMIT $3
                """,
                user_id,
                contact_id,
                limit,
            )
            return [ContactActivity(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch contact activities")

    async def get_activities_for_company(
        self,
        user_id: str,
        company_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get all contact activities for a company."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ca.*,
                    c.first_name,
                    c.last_name
                FROM contact_activities ca
                JOIN contacts c ON c.id = ca.contact_id
                WHERE ca.user_id = $1 AND c.company_id = $2
                ORDER BY ca.occurred_at DESC
                LIMIT $3
                """,
                user_id,
                company_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch company contact activities")

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get recent activities across all contacts."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ca.*,
                    c.first_name,
                    c.last_name,
                    co.name as company_name
                FROM contact_activities ca
                JOIN contacts c ON c.id = ca.contact_id
                JOIN companies co ON co.id = c.company_id
                WHERE ca.user_id = $1
                ORDER BY ca.occurred_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch recent contact activities")


contact_tracking_dao = ContactTrackingDAO()
