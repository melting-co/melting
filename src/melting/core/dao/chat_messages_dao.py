"""
ChatMessages DAO - manages chat message entities.

Tables accessed:
- chat_messages
"""

import json
from typing import List, Optional

from melting.core.agent.models import ChatMessage
from melting.core.dao.base_dao import BaseDAO


class ChatMessagesDAO(BaseDAO):
    """Data access for chat message entities."""

    async def create(
        self,
        session_id: str,
        role: str,
        content: Optional[str] = None,
        tool_calls: Optional[list] = None,
        tool_results: Optional[list] = None,
        agent_run_id: Optional[str] = None,
        model: Optional[str] = None,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        cost_cents: Optional[float] = None,
    ) -> ChatMessage:
        """Create a new chat message."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO chat_messages (
                    session_id, role, content,
                    tool_calls, tool_results,
                    agent_run_id, model,
                    input_tokens, output_tokens, cost_cents
                )
                VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8, $9, $10)
                RETURNING *
                """,
                session_id,
                role,
                content,
                json.dumps(tool_calls) if tool_calls is not None else None,
                json.dumps(tool_results) if tool_results is not None else None,
                agent_run_id,
                model,
                input_tokens,
                output_tokens,
                cost_cents,
            )
            return ChatMessage(**dict(row))

        return await self._execute_query(query, "Failed to create chat message")

    async def list_by_session(
        self,
        session_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ChatMessage]:
        """List messages for a session, ordered by created_at ASC."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM chat_messages
                WHERE session_id = $1
                ORDER BY created_at ASC
                LIMIT $2 OFFSET $3
                """,
                session_id,
                limit,
                offset,
            )
            return [ChatMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list chat messages")

    async def list_by_run(self, agent_run_id: str) -> List[ChatMessage]:
        """List messages for an agent run, ordered by created_at ASC."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM chat_messages
                WHERE agent_run_id = $1
                ORDER BY created_at ASC
                """,
                agent_run_id,
            )
            return [ChatMessage(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list chat messages by run")


chat_messages_dao = ChatMessagesDAO()
