"""Data Access Object for dashboard statistics"""
from typing import Any, Dict, List

from melting.core.dao.base_dao import BaseDAO


class DashboardDAO(BaseDAO):
    """DAO for dashboard statistics - aggregates data from multiple tables"""

    async def get_companies_by_status(self, user_id: str) -> Dict[str, int]:
        """Get company counts grouped by status for a user"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM user_companies
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to fetch company stats")

    async def get_jobs_by_status(self, user_id: str) -> Dict[str, int]:
        """Get job counts grouped by status for a user"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM user_jobs
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to fetch job stats")

    async def get_contacts_by_status(self, user_id: str) -> Dict[str, int]:
        """Get contact counts grouped by status for a user"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM user_contacts
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to fetch contact stats")

    async def get_messages_by_status(self, user_id: str) -> Dict[str, int]:
        """Get message counts grouped by status for a user"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM email_messages
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to fetch message stats")

    async def get_recent_activity(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent activity across all tracked entities.

        Returns activities from:
        - user_companies (company_tracked)
        - user_jobs (job_tracked)
        - user_contacts (contact_tracked)
        - email_messages (message_sent, message_received)
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                (
                    SELECT
                        'company_tracked' as activity_type,
                        uc.created_at as timestamp,
                        c.id as entity_id,
                        c.name as entity_name,
                        uc.status as status
                    FROM user_companies uc
                    JOIN companies c ON c.id = uc.company_id
                    WHERE uc.user_id = $1
                    ORDER BY uc.created_at DESC
                    LIMIT $2
                )
                UNION ALL
                (
                    SELECT
                        'job_tracked' as activity_type,
                        uj.created_at as timestamp,
                        j.id as entity_id,
                        j.title as entity_name,
                        uj.status as status
                    FROM user_jobs uj
                    JOIN jobs j ON j.id = uj.job_id
                    WHERE uj.user_id = $1
                    ORDER BY uj.created_at DESC
                    LIMIT $2
                )
                UNION ALL
                (
                    SELECT
                        'contact_tracked' as activity_type,
                        uco.created_at as timestamp,
                        co.id as entity_id,
                        co.first_name || ' ' || co.last_name as entity_name,
                        uco.status as status
                    FROM user_contacts uco
                    JOIN contacts co ON co.id = uco.contact_id
                    WHERE uco.user_id = $1
                    ORDER BY uco.created_at DESC
                    LIMIT $2
                )
                UNION ALL
                (
                    SELECT
                        'message_' || direction as activity_type,
                        em.created_at as timestamp,
                        em.id as entity_id,
                        em.subject as entity_name,
                        em.status as status
                    FROM email_messages em
                    WHERE em.user_id = $1
                    ORDER BY em.created_at DESC
                    LIMIT $2
                )
                ORDER BY timestamp DESC
                LIMIT $2
                """,
                user_id,
                limit
            )
            return [
                {
                    "activity_type": row["activity_type"],
                    "timestamp": row["timestamp"].isoformat() if row["timestamp"] else None,
                    "entity_id": str(row["entity_id"]),
                    "entity_name": row["entity_name"],
                    "status": row["status"],
                }
                for row in rows
            ]

        return await self._execute_query(query, "Failed to fetch recent activity")


# Singleton instance
dashboard_dao = DashboardDAO()
