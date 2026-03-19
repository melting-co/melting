"""Digest DAO - manages digest history data."""

import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from melting.core.dao.base_dao import BaseDAO


class _DigestEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, UUID):
            return str(obj)
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        return super().default(obj)


class DigestDAO(BaseDAO):
    """Data access for digest history."""

    @staticmethod
    def _serialize_row(row) -> Dict[str, Any]:
        d = dict(row)
        for key in ("id", "user_id"):
            if key in d and isinstance(d[key], UUID):
                d[key] = str(d[key])
        return d

    async def create(
        self,
        user_id: str,
        digest_date: date,
        digest_json: dict,
    ) -> Dict[str, Any]:
        """Insert a new digest record."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO digest_history (user_id, digest_date, digest_json)
                VALUES ($1, $2, $3)
                RETURNING *
                """,
                user_id, digest_date, json.dumps(digest_json, cls=_DigestEncoder),
            )
            return self._serialize_row(row)

        return await self._execute_query(query, "Failed to create digest")

    async def get_by_user_and_date(
        self,
        user_id: str,
        digest_date: date,
    ) -> Optional[Dict[str, Any]]:
        """Fetch a specific digest for a user on a given date."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM digest_history WHERE user_id = $1 AND digest_date = $2",
                user_id, digest_date,
            )
            return self._serialize_row(row) if row else None

        return await self._execute_query(query, "Failed to fetch digest")

    async def get_history_by_user(
        self,
        user_id: str,
        limit: int = 10,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Fetch paginated digest history for a user."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM digest_history
                WHERE user_id = $1
                ORDER BY digest_date DESC
                LIMIT $2 OFFSET $3
                """,
                user_id, limit, offset,
            )
            return [self._serialize_row(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch digest history")

    async def mark_email_sent(
        self,
        digest_id: str,
        email_message_id: str,
    ) -> None:
        """Mark a digest as successfully emailed."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE digest_history
                SET email_sent = TRUE, email_message_id = $2
                WHERE id = $1
                """,
                digest_id, email_message_id,
            )

        await self._execute_query(query, "Failed to mark digest as sent")

    async def mark_email_failed(
        self,
        digest_id: str,
        error_message: str,
    ) -> None:
        """Mark a digest email as failed."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE digest_history
                SET email_sent = FALSE, error_message = $2
                WHERE id = $1
                """,
                digest_id, error_message,
            )

        await self._execute_query(query, "Failed to mark digest as failed")


digest_dao = DigestDAO()
