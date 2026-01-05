"""DAO for job_activities table - tracks timeline of job-related events."""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.pursuit.models import JobActivity
from melting.core.utils.jsonb_utils import jsonb_to_dict, row_to_dict, to_jsonb


class JobActivitiesDAO(BaseDAO):
    """Data access for job activity timeline."""

    async def create_activity(
        self,
        user_id: str,
        job_id: str,
        activity_type: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> JobActivity:
        """Record a new activity in the job timeline."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO job_activities (user_id, job_id, activity_type, details)
                VALUES ($1, $2, $3, $4)
                RETURNING *
                """,
                user_id,
                job_id,
                activity_type,
                to_jsonb(details),
            )
            return self._row_to_activity(row)

        return await self._execute_query(query, "Failed to create job activity")

    async def get_activities_for_job(
        self, user_id: str, job_id: str, limit: int = 50
    ) -> List[JobActivity]:
        """Get activity timeline for a specific job, newest first."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM job_activities
                WHERE user_id = $1 AND job_id = $2
                ORDER BY created_at DESC
                LIMIT $3
                """,
                user_id,
                job_id,
                limit,
            )
            return [self._row_to_activity(row) for row in rows]

        return await self._execute_query(query, "Failed to get job activities")

    async def get_recent_activities_for_user(
        self, user_id: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get recent activities across all jobs with job details for dashboard."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    a.*,
                    j.title as job_title,
                    c.name as company_name,
                    c.id as company_id
                FROM job_activities a
                JOIN jobs j ON a.job_id = j.id
                JOIN companies c ON j.company_id = c.id
                WHERE a.user_id = $1
                ORDER BY a.created_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get recent activities")

    async def get_activities_by_type(
        self, user_id: str, activity_type: str, limit: int = 50
    ) -> List[JobActivity]:
        """Filter activities by type (e.g., all interviews scheduled)."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM job_activities
                WHERE user_id = $1 AND activity_type = $2
                ORDER BY created_at DESC
                LIMIT $3
                """,
                user_id,
                activity_type,
                limit,
            )
            return [self._row_to_activity(row) for row in rows]

        return await self._execute_query(query, "Failed to get activities by type")

    async def delete_activities_for_job(self, user_id: str, job_id: str) -> int:
        """Remove all activities for a job (when untracking)."""

        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM job_activities
                WHERE user_id = $1 AND job_id = $2
                """,
                user_id,
                job_id,
            )
            # Result is "DELETE N"
            return int(result.split()[-1])

        return await self._execute_query(query, "Failed to delete job activities")

    async def count_activities_by_type(self, user_id: str) -> Dict[str, int]:
        """Get counts of activities by type for analytics."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT activity_type, COUNT(*) as count
                FROM job_activities
                WHERE user_id = $1
                GROUP BY activity_type
                """,
                user_id,
            )
            return {row["activity_type"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to count activities")

    def _row_to_activity(self, row) -> JobActivity:
        """Convert database row to JobActivity model."""
        return JobActivity(
            id=str(row["id"]),
            user_id=str(row["user_id"]),
            job_id=str(row["job_id"]),
            activity_type=row["activity_type"],
            details=jsonb_to_dict(row["details"]) if row["details"] else None,
            created_at=row["created_at"],
        )


# Singleton instance
job_activities_dao = JobActivitiesDAO()
