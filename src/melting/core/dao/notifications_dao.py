"""Notifications Data Access Object"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.jsonb_utils import dict_to_jsonb
from melting.core.exceptions import SystemOperationException


class NotificationsDAO:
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
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
                return dict(row) if row else None
        except Exception as e:
            raise SystemOperationException(f"Failed to create notification", e)
        finally:
            await release_connection(managed_conn)

    async def get_unread(
        self,
        user_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get unread notifications for a user"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
                return [dict(row) for row in rows]
        except Exception as e:
            raise SystemOperationException(f"Failed to get unread notifications", e)
        finally:
            await release_connection(managed_conn)

    async def get_all(
        self,
        user_id: str,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get all notifications for a user (read and unread)"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
                return [dict(row) for row in rows]
        except Exception as e:
            raise SystemOperationException(f"Failed to get notifications", e)
        finally:
            await release_connection(managed_conn)

    async def mark_read(self, notification_id: str) -> None:
        """Mark a notification as read"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    """
                    UPDATE notifications
                    SET is_read = TRUE, read_at = NOW()
                    WHERE id = $1
                    """,
                    notification_id
                )
        except Exception as e:
            raise SystemOperationException(f"Failed to mark notification as read", e)
        finally:
            await release_connection(managed_conn)

    async def mark_all_read(self, user_id: str) -> int:
        """Mark all notifications as read for a user"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                result = await conn.execute(
                    """
                    UPDATE notifications
                    SET is_read = TRUE, read_at = NOW()
                    WHERE user_id = $1 AND is_read = FALSE
                    """,
                    user_id
                )
                # Extract count from result string "UPDATE N"
                count = int(result.split()[-1]) if result else 0
                return count
        except Exception as e:
            raise SystemOperationException(f"Failed to mark all notifications as read", e)
        finally:
            await release_connection(managed_conn)

    async def delete(self, notification_id: str) -> None:
        """Delete a notification"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    "DELETE FROM notifications WHERE id = $1",
                    notification_id
                )
        except Exception as e:
            raise SystemOperationException(f"Failed to delete notification", e)
        finally:
            await release_connection(managed_conn)

    async def get_unread_count(self, user_id: str) -> int:
        """Get count of unread notifications"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                count = await conn.fetchval(
                    """
                    SELECT COUNT(*) FROM notifications
                    WHERE user_id = $1 AND is_read = FALSE
                    """,
                    user_id
                )
                return count or 0
        except Exception as e:
            raise SystemOperationException(f"Failed to get unread count", e)
        finally:
            await release_connection(managed_conn)

    async def cleanup_old_notifications(self, days: int = 90) -> int:
        """Delete read notifications older than N days"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                result = await conn.execute(
                    """
                    DELETE FROM notifications
                    WHERE is_read = TRUE
                    AND created_at < NOW() - make_interval(days => $1)
                    """,
                    days
                )
                # Extract count from result string "DELETE N"
                count = int(result.split()[-1]) if result else 0
                return count
        except Exception as e:
            raise SystemOperationException(f"Failed to cleanup old notifications", e)
        finally:
            await release_connection(managed_conn)


# Global singleton instance
notifications_dao = NotificationsDAO()
