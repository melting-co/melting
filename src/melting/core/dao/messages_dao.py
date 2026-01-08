"""Data Access Object for email_messages table"""

import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import Message
from melting.core.utils.jsonb_utils import row_to_dict


class MessagesDAO(BaseDAO):
    """DAO for email_messages table - handles email message persistence"""

    async def create_message(self, data: Dict[str, Any]) -> Message:
        """
        Create a new email message record.

        Args:
            data: Message data including:
                - user_id (required)
                - from_email (required)
                - to_email (required)
                - subject (required)
                - body_text (required)
                - direction (required): 'sent' or 'received'
                - contact_id (optional)
                - company_id (optional)
                - to_name (optional): Recipient display name
                - message_type (optional): 'cold_outreach', 'followup', 'thank_you'
                - status (optional): 'draft', 'sent', 'failed' (default: 'sent')
                - gmail_message_id (optional)
                - gmail_thread_id (optional)
                - template_id (optional)
                - sent_at (optional)
                - received_at (optional)

        Returns:
            Created Message model with all fields including generated id
        """
        async def query(conn):
            # Convert attachments dict to JSON string for JSONB column
            attachments = data.get("attachments")
            attachments_json = json.dumps(attachments) if attachments else None

            row = await conn.fetchrow(
                """
                INSERT INTO email_messages (
                    user_id, contact_id, company_id,
                    from_email, to_email, to_name, subject, body_text,
                    gmail_message_id, gmail_thread_id,
                    direction, status, message_type, template_id,
                    attachments, sent_at, received_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
                RETURNING *
                """,
                data["user_id"],
                data.get("contact_id"),
                data.get("company_id"),
                data["from_email"],
                data["to_email"],
                data.get("to_name"),
                data["subject"],
                data["body_text"],
                data.get("gmail_message_id"),
                data.get("gmail_thread_id"),
                data["direction"],
                data.get("status"),
                data.get("message_type"),
                data.get("template_id"),
                attachments_json,
                data.get("sent_at"),
                data.get("received_at")
            )
            return Message(**dict(row))

        return await self._execute_query(query, "Failed to create message")

    async def get_by_id(self, message_id: str) -> Optional[Message]:
        """
        Get message by ID.

        Args:
            message_id: Message UUID

        Returns:
            Message model or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM email_messages WHERE id = $1",
                message_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message")

    async def get_by_gmail_message_id(self, gmail_message_id: str) -> Optional[Message]:
        """
        Get message by Gmail message ID (for deduplication).

        Args:
            gmail_message_id: Gmail API message ID

        Returns:
            Message model or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM email_messages WHERE gmail_message_id = $1",
                gmail_message_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message by Gmail ID")

    async def get_user_messages(
        self,
        user_id: str,
        direction: Optional[str] = None,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Message]:
        """
        Get messages for a user with optional filters.

        Args:
            user_id: User UUID
            direction: Filter by 'sent' or 'received'
            contact_id: Filter by contact
            company_id: Filter by company
            limit: Maximum results
            offset: Pagination offset

        Returns:
            List of Message models
        """
        async def query(conn):
            conditions = ["user_id = $1"]
            params = [user_id]
            param_num = 2

            if direction:
                conditions.append(f"direction = ${param_num}")
                params.append(direction)
                param_num += 1

            if contact_id:
                conditions.append(f"contact_id = ${param_num}")
                params.append(contact_id)
                param_num += 1

            if company_id:
                conditions.append(f"company_id = ${param_num}")
                params.append(company_id)
                param_num += 1

            where_clause = " AND ".join(conditions)
            params.extend([limit, offset])

            rows = await conn.fetch(
                f"""
                SELECT * FROM email_messages
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
                """,
                *params
            )
            return [Message(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch user messages")

    async def get_thread_messages(
        self,
        user_id: str,
        gmail_thread_id: str
    ) -> List[Message]:
        """
        Get all messages in a Gmail thread.

        Args:
            user_id: User UUID
            gmail_thread_id: Gmail thread ID

        Returns:
            List of Message models ordered by timestamp
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM email_messages
                WHERE user_id = $1 AND gmail_thread_id = $2
                ORDER BY COALESCE(sent_at, received_at, created_at) ASC
                """,
                user_id,
                gmail_thread_id
            )
            return [Message(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch thread messages")

    async def get_conversation_with_contact(
        self,
        user_id: str,
        contact_id: str
    ) -> List[Message]:
        """
        Get all messages exchanged with a specific contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of Message models ordered by timestamp
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM email_messages
                WHERE user_id = $1 AND contact_id = $2
                ORDER BY COALESCE(sent_at, received_at, created_at) ASC
                """,
                user_id,
                contact_id
            )
            return [Message(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch conversation")

    async def update_message(
        self,
        message_id: str,
        data: Dict[str, Any]
    ) -> Optional[Message]:
        """
        Update a message record.

        Args:
            message_id: Message UUID
            data: Fields to update

        Returns:
            Updated Message model or None if not found
        """
        async def query(conn):
            # Build dynamic UPDATE query
            update_fields = []
            values = [message_id]
            param_num = 2

            allowed_fields = [
                "subject", "body_text", "to_name", "to_email",
                "gmail_message_id", "gmail_thread_id",
                "status", "message_type", "sent_at", "received_at",
                "attachments"
            ]

            for field in allowed_fields:
                if field in data:
                    update_fields.append(f"{field} = ${param_num}")
                    # Convert attachments dict to JSON string for JSONB column
                    if field == "attachments" and data[field] is not None:
                        values.append(json.dumps(data[field]))
                    else:
                        values.append(data[field])
                    param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM email_messages WHERE id = $1",
                    message_id
                )
                return Message(**dict(row)) if row else None

            query_str = f"""
                UPDATE email_messages
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update message")

    # ============================================
    # DRAFT-SPECIFIC METHODS
    # ============================================

    async def get_by_id_and_user(
        self,
        message_id: str,
        user_id: str
    ) -> Optional[Message]:
        """Get message by ID, ensuring it belongs to user (security check)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM email_messages WHERE id = $1 AND user_id = $2",
                message_id,
                user_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch message")

    async def list_messages_for_company(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        exclude_handled_received: bool = True,
        limit: int = 50,
        offset: int = 0
    ) -> List[Message]:
        """
        List messages for a user and company (for Messages tab).

        Args:
            user_id: User ID
            company_id: Company ID
            status: Optional status filter (draft, sent, failed)
            exclude_handled_received: If True, exclude received messages where handled=True
            limit: Maximum results
            offset: Pagination offset

        Returns:
            List of Message models ordered by updated_at
        """
        async def query(conn):
            # Build conditions
            conditions = ["user_id = $1", "company_id = $2"]
            params = [user_id, company_id]
            param_num = 3

            if status:
                conditions.append(f"status = ${param_num}")
                params.append(status)
                param_num += 1

            # Exclude handled received messages (they've been replied to)
            if exclude_handled_received:
                conditions.append("NOT (direction = 'received' AND handled = TRUE)")

            where_clause = " AND ".join(conditions)
            params.extend([limit, offset])

            rows = await conn.fetch(
                f"""
                SELECT * FROM email_messages
                WHERE {where_clause}
                ORDER BY updated_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
                """,
                *params
            )
            return [Message(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list messages")

    async def get_draft_for_contact(
        self,
        user_id: str,
        company_id: str,
        contact_id: str
    ) -> Optional[Message]:
        """
        Get existing draft for a specific contact (for upsert logic).

        Returns the most recent draft for this user/company/contact combination.
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM email_messages
                WHERE user_id = $1
                  AND company_id = $2
                  AND contact_id = $3
                  AND status = 'draft'
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                user_id, company_id, contact_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch draft")

    async def update_message_with_user_check(
        self,
        message_id: str,
        user_id: str,
        data: Dict[str, Any]
    ) -> Optional[Message]:
        """
        Update a message (validates user ownership).

        Args:
            message_id: Message ID
            user_id: User ID (for ownership validation)
            data: Fields to update

        Returns:
            Updated Message model, or None if not found/not owned
        """
        async def query(conn):
            update_fields = []
            values = [message_id, user_id]
            param_num = 3

            allowed_fields = [
                "subject", "body_text", "to_name", "to_email",
                "status", "message_type", "sent_at",
                "gmail_message_id", "gmail_thread_id",
                "attachments"
            ]

            for field in allowed_fields:
                if field in data:
                    update_fields.append(f"{field} = ${param_num}")
                    # Convert attachments dict to JSON string for JSONB column
                    if field == "attachments" and data[field] is not None:
                        values.append(json.dumps(data[field]))
                    else:
                        values.append(data[field])
                    param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    "SELECT * FROM email_messages WHERE id = $1 AND user_id = $2",
                    message_id, user_id
                )
                return Message(**dict(row)) if row else None

            query_str = f"""
                UPDATE email_messages
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1 AND user_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update message")

    async def delete_message_with_user_check(
        self,
        message_id: str,
        user_id: str
    ) -> bool:
        """
        Delete a message (validates user ownership).

        Args:
            message_id: Message ID
            user_id: User ID (for ownership validation)

        Returns:
            True if deleted, False if not found/not owned
        """
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM email_messages WHERE id = $1 AND user_id = $2",
                message_id, user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete message")

    async def mark_as_sent(
        self,
        message_id: str,
        user_id: str,
        gmail_message_id: Optional[str] = None,
        gmail_thread_id: Optional[str] = None
    ) -> Optional[Message]:
        """
        Mark a message as sent with Gmail tracking info.

        Args:
            message_id: Message ID
            user_id: User ID (for ownership validation)
            gmail_message_id: Gmail message ID from send response
            gmail_thread_id: Gmail thread ID from send response

        Returns:
            Updated Message model, or None if not found/not owned
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE email_messages
                SET status = 'sent',
                    sent_at = NOW(),
                    gmail_message_id = COALESCE($3, gmail_message_id),
                    gmail_thread_id = COALESCE($4, gmail_thread_id),
                    updated_at = NOW()
                WHERE id = $1 AND user_id = $2
                RETURNING *
                """,
                message_id, user_id, gmail_message_id, gmail_thread_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as sent")

    async def count_messages_by_company(
        self,
        user_id: str,
        company_id: str
    ) -> int:
        """
        Get count of messages for a specific company.

        Lightweight alternative to list_messages_for_company() when
        only the count is needed (e.g., for tab badges).

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Count of messages for this company
        """
        async def query(conn):
            result = await conn.fetchval(
                """
                SELECT COUNT(*)
                FROM email_messages
                WHERE user_id = $1
                  AND company_id = $2
                """,
                user_id,
                company_id
            )
            return result or 0

        return await self._execute_query(
            query,
            "Failed to count messages for company"
        )

    async def get_sent_messages_with_thread_ids(
        self,
        user_id: str,
        contact_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Get sent messages that have gmail_thread_id for specified contacts.

        Used by inbox monitoring to find threads to check for responses.

        Args:
            user_id: User UUID
            contact_ids: List of contact UUIDs to check

        Returns:
            List of message dicts with gmail_thread_id, contact_id, etc.
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT em.id, em.contact_id, em.to_email, em.subject,
                       em.gmail_thread_id, em.gmail_message_id, em.sent_at,
                       c.first_name, c.last_name, c.email as contact_email,
                       comp.name as company_name, c.company_id
                FROM email_messages em
                LEFT JOIN contacts c ON em.contact_id = c.id
                LEFT JOIN companies comp ON c.company_id = comp.id
                WHERE em.user_id = $1
                  AND em.direction = 'sent'
                  AND em.gmail_thread_id IS NOT NULL
                  AND em.contact_id = ANY($2)
                ORDER BY em.sent_at DESC
                """,
                user_id, contact_ids
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch sent messages with thread IDs")

    async def has_received_message_by_gmail_id(
        self,
        user_id: str,
        gmail_message_id: str
    ) -> bool:
        """
        Check if a specific Gmail message has already been recorded.

        Used by inbox monitoring to avoid recording duplicate messages,
        while still allowing multiple responses in the same thread.

        Args:
            user_id: User UUID
            gmail_message_id: Gmail message ID (unique per message)

        Returns:
            True if this specific message is already recorded
        """
        async def query(conn):
            result = await conn.fetchval(
                """
                SELECT EXISTS(
                    SELECT 1 FROM email_messages
                    WHERE user_id = $1
                      AND gmail_message_id = $2
                )
                """,
                user_id, gmail_message_id
            )
            return result

        return await self._execute_query(query, "Failed to check for received message")

    async def mark_as_handled(
        self,
        message_id: str,
        user_id: str
    ) -> Optional[Message]:
        """
        Mark a received message as handled (user has replied).

        Args:
            message_id: Message UUID
            user_id: User UUID (for ownership validation)

        Returns:
            Updated Message model, or None if not found/not owned
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE email_messages
                SET handled = TRUE, updated_at = NOW()
                WHERE id = $1 AND user_id = $2 AND direction = 'received'
                RETURNING *
                """,
                message_id, user_id
            )
            return Message(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark message as handled")


# Singleton instance
messages_dao = MessagesDAO()
