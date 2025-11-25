"""Data Access Object for email_messages table"""

from typing import Any, Dict, List, Optional

from melting.core.common.jsonb_utils import row_to_dict
from melting.core.dao.base_dao import BaseDAO


class MessagesDAO(BaseDAO):
    """DAO for email_messages table - handles email message persistence"""

    async def create_message(self, data: Dict[str, Any]) -> Dict[str, Any]:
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
                - gmail_message_id (optional)
                - gmail_thread_id (optional)
                - template_id (optional)
                - sent_at (optional)
                - received_at (optional)

        Returns:
            Created message dict with all fields including generated id
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO email_messages (
                    user_id, contact_id, company_id,
                    from_email, to_email, subject, body_text,
                    gmail_message_id, gmail_thread_id,
                    direction, status, template_id,
                    sent_at, received_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                RETURNING *
                """,
                data["user_id"],
                data.get("contact_id"),
                data.get("company_id"),
                data["from_email"],
                data["to_email"],
                data["subject"],
                data["body_text"],
                data.get("gmail_message_id"),
                data.get("gmail_thread_id"),
                data["direction"],
                data.get("status", "sent"),
                data.get("template_id"),
                data.get("sent_at"),
                data.get("received_at")
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to create message")

    async def get_by_id(self, message_id: str) -> Optional[Dict[str, Any]]:
        """
        Get message by ID.

        Args:
            message_id: Message UUID

        Returns:
            Message dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM email_messages WHERE id = $1",
                message_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch message")

    async def get_by_gmail_message_id(self, gmail_message_id: str) -> Optional[Dict[str, Any]]:
        """
        Get message by Gmail message ID (for deduplication).

        Args:
            gmail_message_id: Gmail API message ID

        Returns:
            Message dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM email_messages WHERE gmail_message_id = $1",
                gmail_message_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch message by Gmail ID")

    async def get_user_messages(
        self,
        user_id: str,
        direction: Optional[str] = None,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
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
            List of message dicts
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
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch user messages")

    async def get_thread_messages(
        self,
        user_id: str,
        gmail_thread_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all messages in a Gmail thread.

        Args:
            user_id: User UUID
            gmail_thread_id: Gmail thread ID

        Returns:
            List of message dicts ordered by timestamp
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
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch thread messages")

    async def get_conversation_with_contact(
        self,
        user_id: str,
        contact_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all messages exchanged with a specific contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of message dicts ordered by timestamp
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
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch conversation")

    async def update_message(
        self,
        message_id: str,
        data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update a message record.

        Args:
            message_id: Message UUID
            data: Fields to update

        Returns:
            Updated message dict or None if not found
        """
        async def query(conn):
            # Build dynamic UPDATE query
            update_fields = []
            values = [message_id]
            param_num = 2

            allowed_fields = [
                "gmail_message_id", "gmail_thread_id",
                "status", "sent_at", "received_at"
            ]

            for field in allowed_fields:
                if field in data:
                    update_fields.append(f"{field} = ${param_num}")
                    values.append(data[field])
                    param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM email_messages WHERE id = $1",
                    message_id
                )
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE email_messages
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update message")


# Singleton instance
messages_dao = MessagesDAO()
