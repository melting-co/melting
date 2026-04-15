"""
ChatSessions DAO - manages chat session entities.

Tables accessed:
- chat_sessions
"""

from typing import List, Optional

from melting.core.agent.models import ChatSession
from melting.core.dao.base_dao import BaseDAO

_ALLOWED_UPDATE_FIELDS = {"title", "status", "model", "ma_agent_id", "ma_session_id"}


class ChatSessionsDAO(BaseDAO):
    """Data access for chat session entities."""

    async def create(self, user_id: str, model: str, title: Optional[str] = None) -> ChatSession:
        """Create a new chat session."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO chat_sessions (user_id, model, title)
                VALUES ($1, $2, $3)
                RETURNING *
                """,
                user_id,
                model,
                title,
            )
            return ChatSession(**dict(row))

        return await self._execute_query(query, "Failed to create chat session")

    async def get_by_id(self, session_id: str, user_id: str) -> Optional[ChatSession]:
        """Get chat session by ID, scoped to user."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM chat_sessions WHERE id = $1 AND user_id = $2",
                session_id,
                user_id,
            )
            return ChatSession(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch chat session")

    async def list_by_user(
        self,
        user_id: str,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[ChatSession]:
        """List chat sessions for a user, ordered by updated_at DESC.

        Includes last_message_preview: truncated content of the most recent
        assistant message (or user message if no assistant reply yet).
        """

        async def query(conn):
            if status is not None:
                rows = await conn.fetch(
                    """
                    SELECT cs.*, (
                        SELECT LEFT(content, 120) FROM chat_messages
                        WHERE session_id = cs.id AND role = 'assistant' AND content IS NOT NULL
                        ORDER BY created_at DESC LIMIT 1
                    ) AS last_message_preview
                    FROM chat_sessions cs
                    WHERE cs.user_id = $1 AND cs.status = $2
                    ORDER BY cs.updated_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id,
                    status,
                    limit,
                    offset,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT cs.*, (
                        SELECT LEFT(content, 120) FROM chat_messages
                        WHERE session_id = cs.id AND role = 'assistant' AND content IS NOT NULL
                        ORDER BY created_at DESC LIMIT 1
                    ) AS last_message_preview
                    FROM chat_sessions cs
                    WHERE cs.user_id = $1
                    ORDER BY cs.updated_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id,
                    limit,
                    offset,
                )
            return [ChatSession(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list chat sessions")

    async def update(self, session_id: str, user_id: str, **fields) -> ChatSession:
        """Update chat session fields. Supports: title, status, model, ma_agent_id, ma_session_id."""
        valid_fields = {k: v for k, v in fields.items() if k in _ALLOWED_UPDATE_FIELDS}
        if not valid_fields:
            return await self.get_by_id(session_id, user_id)

        async def query(conn):
            update_parts = []
            values = [session_id, user_id]
            param_num = 3
            for field, value in valid_fields.items():
                update_parts.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1
            update_parts.append("updated_at = NOW()")
            set_clause = ", ".join(update_parts)
            query_sql = (
                "UPDATE chat_sessions SET " + set_clause  # noqa: ignore principle linter - allowlisted field names
                + " WHERE id = $1 AND user_id = $2 RETURNING *"
            )
            row = await conn.fetchrow(query_sql, *values)
            return ChatSession(**dict(row))

        return await self._execute_query(query, "Failed to update chat session")

    async def delete(self, session_id: str, user_id: str) -> None:
        """Delete chat session (CASCADE deletes messages)."""

        async def query(conn):
            await conn.execute(
                "DELETE FROM chat_sessions WHERE id = $1 AND user_id = $2",
                session_id,
                user_id,
            )

        return await self._execute_query(query, "Failed to delete chat session")


chat_sessions_dao = ChatSessionsDAO()
