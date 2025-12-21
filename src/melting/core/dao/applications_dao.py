"""Applications Data Access Object - Onboarding/waitlist system"""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO


class ApplicationsDAO(BaseDAO):
    """Data access object for applications table (onboarding/waitlist system)"""

    async def create(
        self,
        email: str,
        name: str,
        why_join: str,
        current_activities: str,
        background: str,
        looking_for: str,
        job_search_process: str,
        job_priorities: str,
        linkedin_url: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create a new application"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO applications (
                    email, name, linkedin_url, why_join, current_activities,
                    background, looking_for, job_search_process, job_priorities,
                    ip_address, status, created_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'pending', NOW())
                RETURNING *
                """,
                email,
                name,
                linkedin_url,
                why_join,
                current_activities,
                background,
                looking_for,
                job_search_process,
                job_priorities,
                ip_address
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to create application")

    async def get_by_id(self, application_id: str) -> Optional[Dict[str, Any]]:
        """Get an application by ID"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM applications WHERE id = $1",
                application_id
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to get application")

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get an application by email"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM applications WHERE LOWER(email) = LOWER($1)",
                email
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to get application by email")

    async def get_all(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get all applications, optionally filtered by status"""
        async def query(conn):
            if status:
                rows = await conn.fetch(
                    """
                    SELECT * FROM applications
                    WHERE status = $1
                    ORDER BY created_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    status,
                    limit,
                    offset
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM applications
                    ORDER BY created_at DESC
                    LIMIT $1 OFFSET $2
                    """,
                    limit,
                    offset
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get applications")

    async def get_count(self, status: Optional[str] = None) -> int:
        """Get count of applications, optionally filtered by status"""
        async def query(conn):
            if status:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM applications WHERE status = $1",
                    status
                )
            else:
                count = await conn.fetchval("SELECT COUNT(*) FROM applications")
            return count or 0

        return await self._execute_query(query, "Failed to get application count")

    async def update_status(
        self,
        application_id: str,
        status: str,
        reviewed_by: str
    ) -> Optional[Dict[str, Any]]:
        """Update application status (approve/waitlist)"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE applications
                SET status = $2, reviewed_at = NOW(), reviewed_by = $3
                WHERE id = $1
                RETURNING *
                """,
                application_id,
                status,
                reviewed_by
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to update application status")

    async def update_admin_notes(
        self,
        application_id: str,
        admin_notes: str
    ) -> Optional[Dict[str, Any]]:
        """Update admin notes on an application"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE applications
                SET admin_notes = $2
                WHERE id = $1
                RETURNING *
                """,
                application_id,
                admin_notes
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to update admin notes")

    async def update(
        self,
        application_id: str,
        admin_notes: Optional[str] = None,
        status: Optional[str] = None,
        reviewed_by: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Update application fields (admin_notes and/or status)"""
        async def query(conn):
            # Use COALESCE to conditionally update fields
            # Only updates fields where new value is provided (not None)
            row = await conn.fetchrow(
                """
                UPDATE applications
                SET
                    admin_notes = COALESCE($2, admin_notes),
                    status = COALESCE($3, status),
                    reviewed_at = CASE WHEN $3 IS NOT NULL THEN NOW() ELSE reviewed_at END,
                    reviewed_by = CASE WHEN $3 IS NOT NULL THEN $4 ELSE reviewed_by END
                WHERE id = $1
                RETURNING *
                """,
                application_id,
                admin_notes,
                status,
                reviewed_by
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to update application")

    async def exists_by_email(self, email: str) -> bool:
        """Check if an application with this email already exists"""
        async def query(conn):
            count = await conn.fetchval(
                "SELECT COUNT(*) FROM applications WHERE LOWER(email) = LOWER($1)",
                email
            )
            return count > 0

        return await self._execute_query(query, "Failed to check application existence")


# Global singleton instance
applications_dao = ApplicationsDAO()
