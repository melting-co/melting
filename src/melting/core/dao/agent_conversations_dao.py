"""Data Access Object for agent_conversations and agent_messages tables"""
import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO


class AgentConversationsDAO(BaseDAO):
    """DAO for agent conversation persistence"""

    async def create_conversation(
        self,
        conversation_id: str,
        user_id: str,
        agent_type: str,
        company_id: Optional[str] = None,
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create a new conversation"""
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO agent_conversations (id, user_id, agent_type, company_id, title, metadata)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                conversation_id,
                user_id,
                agent_type,
                company_id,
                title,
                json.dumps(metadata) if metadata else "{}"
            )
            return conversation_id

        return await self._execute_query(query, "Failed to create conversation")

    async def get_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get conversation by ID (validates user ownership)"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM agent_conversations
                WHERE id = $1 AND user_id = $2
                """,
                conversation_id,
                user_id
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch conversation")

    async def get_recent_conversation(
        self,
        user_id: str,
        agent_type: str,
        company_id: Optional[str] = None
    ) -> Optional[str]:
        """Get most recent conversation ID for resume"""
        async def query(conn):
            if company_id:
                row = await conn.fetchrow(
                    """
                    SELECT id FROM agent_conversations
                    WHERE user_id = $1 AND agent_type = $2 AND company_id = $3
                    ORDER BY updated_at DESC
                    LIMIT 1
                    """,
                    user_id,
                    agent_type,
                    company_id
                )
            else:
                row = await conn.fetchrow(
                    """
                    SELECT id FROM agent_conversations
                    WHERE user_id = $1 AND agent_type = $2 AND company_id IS NULL
                    ORDER BY updated_at DESC
                    LIMIT 1
                    """,
                    user_id,
                    agent_type
                )
            return row["id"] if row else None

        return await self._execute_query(query, "Failed to fetch recent conversation")

    async def list_conversations(
        self,
        user_id: str,
        agent_type: str,
        company_id: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """List conversations for user, optionally filtered by company"""
        async def query(conn):
            if company_id:
                rows = await conn.fetch(
                    """
                    SELECT c.*,
                           (SELECT COUNT(*) FROM agent_messages m WHERE m.conversation_id = c.id) as message_count
                    FROM agent_conversations c
                    WHERE c.user_id = $1 AND c.agent_type = $2 AND c.company_id = $3
                    ORDER BY c.updated_at DESC
                    LIMIT $4
                    """,
                    user_id,
                    agent_type,
                    company_id,
                    limit
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT c.*,
                           (SELECT COUNT(*) FROM agent_messages m WHERE m.conversation_id = c.id) as message_count
                    FROM agent_conversations c
                    WHERE c.user_id = $1 AND c.agent_type = $2
                    ORDER BY c.updated_at DESC
                    LIMIT $3
                    """,
                    user_id,
                    agent_type,
                    limit
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to list conversations")

    async def get_messages_for_conversation(
        self,
        conversation_id: str,
        user_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get messages in DESC order for token trimming.
        Joins to agent_conversations to verify user owns the conversation.
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT m.*
                FROM agent_messages m
                JOIN agent_conversations c ON m.conversation_id = c.id
                WHERE m.conversation_id = $1 AND c.user_id = $2
                ORDER BY m.sequence_number DESC
                LIMIT $3
                """,
                conversation_id,
                user_id,
                limit
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch messages")

    async def add_message(
        self,
        conversation_id: str,
        sequence_number: int,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        """Add a message to conversation"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO agent_messages (conversation_id, sequence_number, role, content, metadata)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING id
                """,
                conversation_id,
                sequence_number,
                role,
                content,
                json.dumps(metadata) if metadata else "{}"
            )
            # Update conversation updated_at
            await conn.execute(
                """
                UPDATE agent_conversations SET updated_at = NOW()
                WHERE id = $1
                """,
                conversation_id
            )
            return row["id"]

        return await self._execute_query(query, "Failed to add message")

    async def get_next_sequence_number(
        self,
        conversation_id: str
    ) -> int:
        """Get next sequence number for conversation"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT COALESCE(MAX(sequence_number), 0) + 1 as next_seq
                FROM agent_messages
                WHERE conversation_id = $1
                """,
                conversation_id
            )
            return row["next_seq"]

        return await self._execute_query(query, "Failed to get sequence number")

    async def delete_messages(
        self,
        conversation_id: str,
        user_id: str
    ) -> None:
        """Clear all messages from conversation (validates ownership)"""
        async def query(conn):
            # First verify ownership
            row = await conn.fetchrow(
                """
                SELECT id FROM agent_conversations
                WHERE id = $1 AND user_id = $2
                """,
                conversation_id,
                user_id
            )
            if not row:
                return

            await conn.execute(
                """
                DELETE FROM agent_messages
                WHERE conversation_id = $1
                """,
                conversation_id
            )

        return await self._execute_query(query, "Failed to delete messages")

    async def delete_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> bool:
        """Delete conversation and all messages (validates ownership)"""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM agent_conversations
                WHERE id = $1 AND user_id = $2
                """,
                conversation_id,
                user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete conversation")

    async def update_title(
        self,
        conversation_id: str,
        user_id: str,
        title: str
    ) -> bool:
        """Update conversation title (validates ownership)"""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE agent_conversations
                SET title = $1, updated_at = NOW()
                WHERE id = $2 AND user_id = $3
                """,
                title,
                conversation_id,
                user_id
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to update title")


# Global singleton instance
agent_conversations_dao = AgentConversationsDAO()
