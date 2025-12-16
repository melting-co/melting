"""Notifications Data Access Object"""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict


class NotificationsDAO(BaseDAO):
    """Data access object for notifications table"""

    async def create(
        self,
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Create a new notification"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO notifications (
                    user_id, type, title, message,
                    company_id, job_id, metadata, created_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
                RETURNING *
                """,
                user_id,
                notification_type,
                title,
                message,
                company_id,
                job_id,
                dict_to_jsonb(metadata)
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to create notification")

    async def get_unread(
        self,
        user_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get unread notifications for a user"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM notifications
                WHERE user_id = $1 AND is_read = FALSE
                ORDER BY created_at DESC
                LIMIT $2
                """,
                user_id,
                limit
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get unread notifications")

    async def get_all(
        self,
        user_id: str,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get all notifications for a user (read and unread)"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM notifications
                WHERE user_id = $1
                ORDER BY created_at DESC
                LIMIT $2 OFFSET $3
                """,
                user_id,
                limit,
                offset
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get notifications")

    async def mark_read(self, notification_id: str) -> None:
        """Mark a notification as read"""
        async def query(conn):
            await conn.execute(
                """
                UPDATE notifications
                SET is_read = TRUE, read_at = NOW()
                WHERE id = $1
                """,
                notification_id
            )

        await self._execute_query(query, "Failed to mark notification as read")

    async def mark_all_read(self, user_id: str) -> int:
        """Mark all notifications as read for a user"""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE notifications
                SET is_read = TRUE, read_at = NOW()
                WHERE user_id = $1 AND is_read = FALSE
                """,
                user_id
            )
            # Extract count from result string "UPDATE N"
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to mark all notifications as read")

    async def delete(self, notification_id: str) -> None:
        """Delete a notification"""
        async def query(conn):
            await conn.execute(
                "DELETE FROM notifications WHERE id = $1",
                notification_id
            )

        await self._execute_query(query, "Failed to delete notification")

    async def get_unread_count(self, user_id: str) -> int:
        """Get count of unread notifications"""
        async def query(conn):
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM notifications
                WHERE user_id = $1 AND is_read = FALSE
                """,
                user_id
            )
            return count or 0

        return await self._execute_query(query, "Failed to get unread count")

    async def cleanup_old_notifications(self, days: int = 90) -> int:
        """Delete read notifications older than N days"""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM notifications
                WHERE is_read = TRUE
                AND created_at < NOW() - make_interval(days => $1)
                """,
                days
            )
            # Extract count from result string "DELETE N"
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to cleanup old notifications")

    async def get_recent_by_type(
        self,
        user_id: str,
        notification_type: str,
        days: int = 7
    ) -> List[Dict[str, Any]]:
        """Get recent notifications of a specific type for a user (last N days)"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM notifications
                WHERE user_id = $1
                AND type = $2
                AND created_at >= NOW() - make_interval(days => $3)
                ORDER BY created_at DESC
                """,
                user_id,
                notification_type,
                days
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch notifications by type")


# Global singleton instance
notifications_dao = NotificationsDAO()
