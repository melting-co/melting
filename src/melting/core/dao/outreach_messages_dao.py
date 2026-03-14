"""
Outreach Messages DAO - V2 Schema

Renamed from messages_dao. V2 changes:
- Table renamed: email_messages -> outreach_messages
- body_text -> body
- direction values: 'sent'/'received' -> 'outbound'/'inbound'
- Added: channel (email/linkedin/sms), sequence_step, attachments JSONB
- Added timestamps: delivered_at, opened_at, replied_at, updated_at
- Added error tracking: error_message, bounce_type
- Dropped: from_email, to_email, to_name, company_id, message_type, handled
  (contact_id links to global contact which has email, company)
"""

import json
import uuid
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import OutreachMessage


class OutreachMessagesDAO(BaseDAO):
    """DAO for outreach_messages table (V2 schema)."""

    # =========================================================================
    # READ
    # =========================================================================

    async def get_by_id(self, message_id: str) -> Optional[OutreachMessage]:
        """Get message by ID."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM outreach_messages WHERE id = $1",
                message_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message")

    async def get_by_id_and_user(
        self,
        message_id: str,
        user_id: str
    ) -> Optional[OutreachMessage]:
        """Get message by ID with user ownership check."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM outreach_messages WHERE id = $1 AND user_id = $2",
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message")

    async def get_by_external_message_id(
        self,
        external_message_id: str,
        user_id: str
    ) -> Optional[OutreachMessage]:
        """Get message by external message ID (for deduplication)."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM outreach_messages WHERE external_message_id = $1 AND user_id = $2",
                external_message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message by external message ID")

    async def get_thread_messages(
        self,
        user_id: str,
        external_thread_id: str
    ) -> List[OutreachMessage]:
        """Get all messages in a external thread."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM outreach_messages
                WHERE user_id = $1 AND external_thread_id = $2
                ORDER BY COALESCE(sent_at, created_at) ASC
                """,
                user_id, external_thread_id
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch thread messages")

    async def get_conversation_with_contact(
        self,
        user_id: str,
        contact_id: str
    ) -> List[OutreachMessage]:
        """Get all messages exchanged with a contact (newest first)."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM outreach_messages
                WHERE user_id = $1 AND contact_id = $2
                ORDER BY COALESCE(sent_at, created_at) DESC
                """,
                user_id, contact_id
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch conversation")

    async def get_contact_threads(
        self,
        user_id: str,
        contact_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get distinct external threads for a contact (for thread picker UI).

        Returns list of threads with subject and last activity, sorted by most recent first.
        Only includes threads that have at least one sent message (excludes draft-only threads).
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT DISTINCT ON (external_thread_id)
                    external_thread_id,
                    subject,
                    COALESCE(sent_at, created_at) as last_message_at
                FROM outreach_messages
                WHERE user_id = $1
                  AND contact_id = $2
                  AND external_thread_id IS NOT NULL
                  AND status = 'sent'
                ORDER BY external_thread_id, COALESCE(sent_at, created_at) DESC
                """,
                user_id, contact_id
            )
            # Re-sort by most recent thread first
            results = [
                {
                    "external_thread_id": row["external_thread_id"],
                    "subject": row["subject"],
                    "last_message_at": row["last_message_at"],
                }
                for row in rows
            ]
            return sorted(results, key=lambda x: x["last_message_at"] or "", reverse=True)

        return await self._execute_query(query, "Failed to fetch contact threads")

    async def get_threads_for_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> List[Dict[str, Any]]:
        """Get distinct threads for a contact (replaces dropped gmail_thread_ids column).

        Returns channel + external_thread_id pairs sorted by most recent activity.
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT channel, external_thread_id,
                       MAX(COALESCE(sent_at, created_at)) as last_activity
                FROM outreach_messages
                WHERE user_id = $1
                  AND contact_id = $2
                  AND external_thread_id IS NOT NULL
                GROUP BY channel, external_thread_id
                ORDER BY last_activity DESC
                """,
                user_id, contact_id
            )
            return [
                {
                    "channel": row["channel"],
                    "external_thread_id": row["external_thread_id"],
                }
                for row in rows
            ]

        return await self._execute_query(query, "Failed to fetch threads for contact")

    async def get_user_messages(  # noqa: DAOStringCheck
        self,
        user_id: str,
        direction: Optional[str] = None,
        contact_id: Optional[str] = None,
        status: Optional[str] = None,
        channel: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[OutreachMessage]:
        """Get messages for a user with optional filters."""
        async def query(conn):
            conditions = ["user_id = $1"]
            params: List[Any] = [user_id]
            param_num = 2

            if direction:
                conditions.append(f"direction = ${param_num}")
                params.append(direction)
                param_num += 1

            if contact_id:
                conditions.append(f"contact_id = ${param_num}")
                params.append(contact_id)
                param_num += 1

            if status:
                conditions.append(f"status = ${param_num}")
                params.append(status)
                param_num += 1

            if channel:
                conditions.append(f"channel = ${param_num}")
                params.append(channel)
                param_num += 1

            params.extend([limit, offset])
            where_clause = " AND ".join(conditions)

            # noqa: SQL-safe - column names are hardcoded, values are parameterized
            rows = await conn.fetch(
                f"""
                SELECT * FROM outreach_messages
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
                """,
                *params
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch user messages")

    async def get_drafts_for_user(self, user_id: str) -> List[OutreachMessage]:
        """Get all draft messages for a user."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM outreach_messages
                WHERE user_id = $1 AND status = 'draft'
                ORDER BY created_at DESC
                """,
                user_id
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch drafts")

    async def get_bounced_messages(self, user_id: str) -> List[OutreachMessage]:
        """For admin review of delivery failures."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM outreach_messages
                WHERE user_id = $1 AND status = 'bounced'
                ORDER BY created_at DESC
                """,
                user_id
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch bounced messages")

    async def has_message_by_external_id(
        self,
        user_id: str,
        external_message_id: str
    ) -> bool:
        """Check if a Gmail message is already recorded (for deduplication)."""
        async def query(conn):
            result = await conn.fetchval(
                """
                SELECT EXISTS(
                    SELECT 1 FROM outreach_messages
                    WHERE user_id = $1 AND external_message_id = $2
                )
                """,
                user_id, external_message_id
            )
            return result

        return await self._execute_query(query, "Failed to check for existing message")

    # =========================================================================
    # CREATE
    # =========================================================================

    async def create(
        self,
        user_id: str,
        contact_id: str,
        body: str,
        channel: str = "email",
        direction: str = "outbound",
        subject: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
        sequence_id: Optional[str] = None,
        template_id: Optional[str] = None,
        sequence_step: Optional[int] = None,
        status: str = "draft",
        external_message_id: Optional[str] = None,
        external_thread_id: Optional[str] = None,
    ) -> OutreachMessage:
        """Create a new outreach message."""
        message_id = str(uuid.uuid4())
        attachments_json = json.dumps(attachments) if attachments else None

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO outreach_messages (
                    id, user_id, contact_id, sequence_id, template_id,
                    channel, direction, subject, body, attachments,
                    external_message_id, external_thread_id, sequence_step, status
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                RETURNING *
                """,
                message_id, user_id, contact_id, sequence_id, template_id,
                channel, direction, subject, body, attachments_json,
                external_message_id, external_thread_id, sequence_step, status
            )
            return OutreachMessage(**dict(row))

        return await self._execute_query(query, "Failed to create message")

    async def create_inbound(
        self,
        user_id: str,
        contact_id: str,
        body: str,
        subject: Optional[str] = None,
        external_message_id: Optional[str] = None,
        external_thread_id: Optional[str] = None,
    ) -> OutreachMessage:
        """Create an inbound message record (contact reply detected by inbox monitoring)."""
        message_id = str(uuid.uuid4())

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO outreach_messages (
                    id, user_id, contact_id, channel, direction,
                    subject, body, external_message_id, external_thread_id, status
                )
                VALUES ($1, $2, $3, 'email', 'inbound', $4, $5, $6, $7, 'replied')
                RETURNING *
                """,
                message_id, user_id, contact_id, subject, body,
                external_message_id, external_thread_id
            )
            return OutreachMessage(**dict(row))

        return await self._execute_query(query, "Failed to create inbound message")

    # =========================================================================
    # UPDATE
    # =========================================================================

    async def update_content(
        self,
        message_id: str,
        user_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[OutreachMessage]:
        """Update message content (for draft editing)."""
        attachments_json = json.dumps(attachments) if attachments is not None else None

        async def query(conn):
            if attachments is not None:
                row = await conn.fetchrow(
                    """
                    UPDATE outreach_messages
                    SET subject = COALESCE($1, subject),
                        body = COALESCE($2, body),
                        attachments = $3,
                        updated_at = NOW()
                    WHERE id = $4 AND user_id = $5 AND status = 'draft'
                    RETURNING *
                    """,
                    subject, body, attachments_json, message_id, user_id
                )
            else:
                row = await conn.fetchrow(
                    """
                    UPDATE outreach_messages
                    SET subject = COALESCE($1, subject),
                        body = COALESCE($2, body),
                        updated_at = NOW()
                    WHERE id = $3 AND user_id = $4 AND status = 'draft'
                    RETURNING *
                    """,
                    subject, body, message_id, user_id
                )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update message content")

    async def mark_queued(self, message_id: str, user_id: str) -> Optional[OutreachMessage]:
        """Mark a draft as queued for sending."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'queued', updated_at = NOW()
                WHERE id = $1 AND user_id = $2 AND status = 'draft'
                RETURNING *
                """,
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as queued")

    async def revert_to_draft(self, message_id: str, user_id: str) -> Optional[OutreachMessage]:
        """Revert a queued message back to draft (on send failure)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'draft', updated_at = NOW()
                WHERE id = $1 AND user_id = $2 AND status = 'queued'
                RETURNING *
                """,
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to revert message to draft")

    async def mark_sent(
        self,
        message_id: str,
        user_id: str,
        external_message_id: Optional[str] = None,
        external_thread_id: Optional[str] = None
    ) -> Optional[OutreachMessage]:
        """Mark message as sent with external tracking IDs."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'sent',
                    sent_at = NOW(),
                    updated_at = NOW(),
                    external_message_id = COALESCE($3, external_message_id),
                    external_thread_id = COALESCE($4, external_thread_id)
                WHERE id = $1 AND user_id = $2 AND status IN ('draft', 'queued')
                RETURNING *
                """,
                message_id, user_id, external_message_id, external_thread_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as sent")

    async def mark_delivered(self, message_id: str, user_id: str) -> Optional[OutreachMessage]:
        """Mark message as delivered (from email tracking)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'delivered', delivered_at = NOW(), updated_at = NOW()
                WHERE id = $1 AND user_id = $2 AND status IN ('sent', 'queued')
                RETURNING *
                """,
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as delivered")

    async def mark_opened(self, message_id: str, user_id: str) -> Optional[OutreachMessage]:
        """Mark message as opened (from tracking pixel)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'opened', opened_at = NOW(), updated_at = NOW()
                WHERE id = $1 AND user_id = $2 AND status IN ('sent', 'delivered')
                RETURNING *
                """,
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as opened")

    async def mark_replied(self, message_id: str, user_id: str) -> Optional[OutreachMessage]:
        """Mark message as replied (response detected)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'replied', replied_at = NOW(), updated_at = NOW()
                WHERE id = $1 AND user_id = $2
                RETURNING *
                """,
                message_id, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as replied")

    async def mark_bounced(
        self,
        message_id: str,
        user_id: str,
        bounce_type: str,
        error_message: Optional[str] = None
    ) -> Optional[OutreachMessage]:
        """Mark message as bounced."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'bounced', bounce_type = $2, error_message = $3, updated_at = NOW()
                WHERE id = $1 AND user_id = $4
                RETURNING *
                """,
                message_id, bounce_type, error_message, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as bounced")

    async def mark_failed(
        self,
        message_id: str,
        user_id: str,
        error_message: str
    ) -> Optional[OutreachMessage]:
        """Mark message as failed (send error)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE outreach_messages
                SET status = 'failed', error_message = $2, updated_at = NOW()
                WHERE id = $1 AND user_id = $3
                RETURNING *
                """,
                message_id, error_message, user_id
            )
            return OutreachMessage(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as failed")

    # =========================================================================
    # DELETE
    # =========================================================================

    async def delete(self, message_id: str, user_id: str) -> bool:
        """Delete a message (only drafts can be deleted)."""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM outreach_messages
                WHERE id = $1 AND user_id = $2 AND status = 'draft'
                """,
                message_id, user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete message")

    # =========================================================================
    # INBOX MONITORING QUERIES
    # =========================================================================

    async def get_sent_messages_with_thread_ids(
        self,
        user_id: str,
        contact_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """Get sent messages with external_thread_id for inbox monitoring."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT om.id, om.contact_id, om.subject,
                       om.external_thread_id, om.external_message_id, om.sent_at,
                       c.first_name, c.last_name, c.email as contact_email,
                       comp.name as company_name, c.company_id
                FROM outreach_messages om
                JOIN contacts c ON om.contact_id = c.id
                JOIN companies comp ON c.company_id = comp.id
                WHERE om.user_id = $1
                  AND om.direction = 'outbound'
                  AND om.status IN ('sent', 'delivered', 'opened')
                  AND om.external_thread_id IS NOT NULL
                  AND om.contact_id = ANY($2)
                ORDER BY om.sent_at DESC
                """,
                user_id, contact_ids
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch sent messages with thread IDs")

    async def get_one_off_drafts_with_contacts(self, user_id: str) -> List[Dict[str, Any]]:
        """Get non-sequence drafts joined with contact and company info.

        Single query replacing O(n) per-draft get_contact() + get_by_id() calls.
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    m.id,
                    m.contact_id,
                    m.subject,
                    m.body,
                    m.created_at,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    co.name as company_name
                FROM outreach_messages m
                JOIN contacts c ON c.id = m.contact_id
                LEFT JOIN companies co ON co.id = c.company_id
                WHERE m.user_id = $1
                  AND m.status = 'draft'
                  AND m.sequence_id IS NULL
                ORDER BY m.created_at DESC
                """,
                user_id,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch one-off drafts with contacts")

    async def get_messages_for_sequence(self, sequence_id: str, user_id: str) -> List[OutreachMessage]:
        """Get all messages for a sequence."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM outreach_messages
                WHERE sequence_id = $1 AND user_id = $2
                ORDER BY created_at ASC
                """,
                sequence_id, user_id
            )
            return [OutreachMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch sequence messages")

    # =========================================================================
    # STATS
    # =========================================================================

    async def count_by_status(self, user_id: str) -> Dict[str, int]:
        """Get message counts grouped by status."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM outreach_messages
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to count messages by status")

    async def count_for_contact(self, user_id: str, contact_id: str) -> int:
        """Get count of messages for a contact."""
        async def query(conn):
            result = await conn.fetchval(
                """
                SELECT COUNT(*) FROM outreach_messages
                WHERE user_id = $1 AND contact_id = $2
                """,
                user_id, contact_id
            )
            return result or 0

        return await self._execute_query(query, "Failed to count messages for contact")


outreach_messages_dao = OutreachMessagesDAO()
