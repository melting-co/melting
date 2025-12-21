"""Pipeline Data Access Object - User's job search pipeline queries"""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict


class PipelineDAO(BaseDAO):
    """
    Data access object for pipeline-related queries.

    Handles queries across user tracking tables (user_companies, user_jobs,
    user_contacts) for pipeline status, dashboard stats, and activity feeds.
    """

    # ============================================
    # PIPELINE SUMMARY & STATUS
    # ============================================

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

    # ============================================
    # PIPELINE COMPANIES (with details)
    # ============================================

    async def get_pipeline_summary(self, user_id: str) -> Dict[str, int]:
        """
        Get count of companies by status for pipeline summary.

        Returns:
            Dict mapping status to count, e.g.:
            {"researching": 5, "outreach_started": 3, "in_conversation": 2, ...}
        """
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

        return await self._execute_query(query, "Failed to get pipeline summary")

    async def get_pipeline_companies(
        self,
        user_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get companies in user's pipeline with company details.

        Args:
            user_id: User ID
            status: Filter by pipeline status
            priority: Filter by priority (low, medium, high)
            limit: Max results
            offset: Pagination offset

        Returns:
            List of user_company records joined with company details
        """
        async def query(conn):
            # Build query based on filters
            if status and priority:
                rows = await conn.fetch(
                    """
                    SELECT
                        uc.*,
                        c.id,
                        c.name,
                        c.website,
                        c.domain,
                        c.logo_url,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id AND cont.company_id = uc.company_id
                        ) as contacts_count,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id
                              AND cont.company_id = uc.company_id
                              AND ucont.status = 'responded'
                        ) as contacts_responded
                    FROM user_companies uc
                    JOIN companies c ON c.id = uc.company_id
                    WHERE uc.user_id = $1 AND uc.status = $2 AND uc.priority = $3
                    ORDER BY
                        CASE uc.priority
                            WHEN 'high' THEN 1
                            WHEN 'medium' THEN 2
                            WHEN 'low' THEN 3
                        END,
                        uc.updated_at DESC
                    LIMIT $4 OFFSET $5
                    """,
                    user_id, status, priority, limit, offset
                )
            elif status:
                rows = await conn.fetch(
                    """
                    SELECT
                        uc.*,
                        c.id,
                        c.name,
                        c.website,
                        c.domain,
                        c.logo_url,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id AND cont.company_id = uc.company_id
                        ) as contacts_count,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id
                              AND cont.company_id = uc.company_id
                              AND ucont.status = 'responded'
                        ) as contacts_responded
                    FROM user_companies uc
                    JOIN companies c ON c.id = uc.company_id
                    WHERE uc.user_id = $1 AND uc.status = $2
                    ORDER BY
                        CASE uc.priority
                            WHEN 'high' THEN 1
                            WHEN 'medium' THEN 2
                            WHEN 'low' THEN 3
                        END,
                        uc.updated_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, status, limit, offset
                )
            elif priority:
                rows = await conn.fetch(
                    """
                    SELECT
                        uc.*,
                        c.id,
                        c.name,
                        c.website,
                        c.domain,
                        c.logo_url,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id AND cont.company_id = uc.company_id
                        ) as contacts_count,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id
                              AND cont.company_id = uc.company_id
                              AND ucont.status = 'responded'
                        ) as contacts_responded
                    FROM user_companies uc
                    JOIN companies c ON c.id = uc.company_id
                    WHERE uc.user_id = $1 AND uc.priority = $2
                    ORDER BY
                        CASE uc.priority
                            WHEN 'high' THEN 1
                            WHEN 'medium' THEN 2
                            WHEN 'low' THEN 3
                        END,
                        uc.updated_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, priority, limit, offset
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT
                        uc.*,
                        c.id,
                        c.name,
                        c.website,
                        c.domain,
                        c.logo_url,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id AND cont.company_id = uc.company_id
                        ) as contacts_count,
                        (
                            SELECT COUNT(*)
                            FROM user_contacts ucont
                            JOIN contacts cont ON cont.id = ucont.contact_id
                            WHERE ucont.user_id = uc.user_id
                              AND cont.company_id = uc.company_id
                              AND ucont.status = 'responded'
                        ) as contacts_responded
                    FROM user_companies uc
                    JOIN companies c ON c.id = uc.company_id
                    WHERE uc.user_id = $1
                    ORDER BY
                        CASE uc.priority
                            WHEN 'high' THEN 1
                            WHEN 'medium' THEN 2
                            WHEN 'low' THEN 3
                        END,
                        uc.updated_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id, limit, offset
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch pipeline companies")

    async def get_pipeline_companies_count(
        self,
        user_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None
    ) -> int:
        """Get total count of companies in pipeline (for pagination)"""
        async def query(conn):
            if status and priority:
                row = await conn.fetchrow(
                    "SELECT COUNT(*) as count FROM user_companies WHERE user_id = $1 AND status = $2 AND priority = $3",
                    user_id, status, priority
                )
            elif status:
                row = await conn.fetchrow(
                    "SELECT COUNT(*) as count FROM user_companies WHERE user_id = $1 AND status = $2",
                    user_id, status
                )
            elif priority:
                row = await conn.fetchrow(
                    "SELECT COUNT(*) as count FROM user_companies WHERE user_id = $1 AND priority = $2",
                    user_id, priority
                )
            else:
                row = await conn.fetchrow(
                    "SELECT COUNT(*) as count FROM user_companies WHERE user_id = $1",
                    user_id
                )
            return row["count"]

        return await self._execute_query(query, "Failed to count pipeline companies")


# Global singleton instance
pipeline_dao = PipelineDAO()
