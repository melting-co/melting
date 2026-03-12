"""Interview DAO - manages interview scheduling and tracking."""

from datetime import datetime
from typing import List, Optional, Tuple

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.interviews import Interview


class InterviewDAO(BaseDAO):
    """Data access for interview CRUD and queries."""

    async def create(
        self,
        user_id: str,
        company_id: str,
        scheduled_at: datetime,
        interview_type: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        duration_minutes: int = 60,
        location: Optional[str] = None,
        round_number: int = 1,
        prep_notes: Optional[str] = None,
        notes: Optional[str] = None,
        status: str = "scheduled",
    ) -> Interview:
        """Create a new interview."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO interviews (
                    user_id, company_id, job_id, contact_id,
                    scheduled_at, duration_minutes, location,
                    interview_type, round_number, status,
                    prep_notes, notes
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                RETURNING *
                """,
                user_id, company_id, job_id, contact_id,
                scheduled_at, duration_minutes, location,
                interview_type, round_number, status,
                prep_notes, notes,
            )
            return Interview(**dict(row))

        return await self._execute_query(query, "Failed to create interview")

    async def get(
        self,
        user_id: str,
        interview_id: str,
    ) -> Optional[Interview]:
        """Get a single interview by ID, scoped to user."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM interviews
                WHERE id = $1 AND user_id = $2
                """,
                interview_id, user_id,
            )
            return Interview(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch interview")

    async def update(
        self,
        user_id: str,
        interview_id: str,
        scheduled_at: Optional[datetime] = None,
        duration_minutes: Optional[int] = None,
        location: Optional[str] = None,
        interview_type: Optional[str] = None,
        round_number: Optional[int] = None,
        status: Optional[str] = None,
        outcome: Optional[str] = None,
        outcome_notes: Optional[str] = None,
        prep_notes: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Optional[Interview]:
        """Update interview fields. Returns None if not found."""

        async def query(conn):
            update_fields = []
            values = [interview_id, user_id]
            param_num = 3

            field_map = {
                "scheduled_at": scheduled_at,
                "duration_minutes": duration_minutes,
                "location": location,
                "interview_type": interview_type,
                "round_number": round_number,
                "status": status,
                "outcome": outcome,
                "outcome_notes": outcome_notes,
                "prep_notes": prep_notes,
                "notes": notes,
            }

            for field_name, field_value in field_map.items():
                if field_value is not None:
                    update_fields.append(f"{field_name} = ${param_num}")
                    values.append(field_value)
                    param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    "SELECT * FROM interviews WHERE id = $1 AND user_id = $2",
                    interview_id, user_id,
                )
                return Interview(**dict(row)) if row else None

            set_clause = ', '.join(update_fields) + ", updated_at = NOW()"
            query_str = f"UPDATE interviews SET {set_clause} WHERE id = $1 AND user_id = $2 RETURNING *"  # noqa

            row = await conn.fetchrow(query_str, *values)
            return Interview(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update interview")

    async def delete(self, user_id: str, interview_id: str) -> bool:
        """Delete an interview. Returns True if deleted, False if not found."""

        async def query(conn):
            result = await conn.execute(
                "DELETE FROM interviews WHERE id = $1 AND user_id = $2",
                interview_id, user_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete interview")

    async def get_by_job(
        self,
        user_id: str,
        job_id: str,
    ) -> List[Interview]:
        """Get all interviews for a specific job."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM interviews
                WHERE user_id = $1 AND job_id = $2
                ORDER BY scheduled_at ASC
                """,
                user_id, job_id,
            )
            return [Interview(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch interviews by job")

    async def get_by_company(
        self,
        user_id: str,
        company_id: str,
    ) -> List[Interview]:
        """Get all interviews for a specific company."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM interviews
                WHERE user_id = $1 AND company_id = $2
                ORDER BY scheduled_at ASC
                """,
                user_id, company_id,
            )
            return [Interview(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch interviews by company")

    async def get_upcoming(
        self,
        user_id: str,
        days: int = 14,
        limit: int = 20,
    ) -> List[Interview]:
        """Get interviews scheduled within the next N days."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM interviews
                WHERE user_id = $1
                  AND scheduled_at >= NOW()
                  AND scheduled_at <= NOW() + ($2 || ' days')::interval
                  AND status IN ('scheduled', 'rescheduled')
                ORDER BY scheduled_at ASC
                LIMIT $3
                """,
                user_id, str(days), limit,
            )
            return [Interview(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch upcoming interviews")

    async def get_by_user(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Interview], int]:
        """Get all interviews for a user with pagination. Returns (interviews, total_count)."""

        async def query(conn):
            count_row = await conn.fetchrow(
                "SELECT COUNT(*) as count FROM interviews WHERE user_id = $1",
                user_id,
            )
            total = count_row["count"]

            rows = await conn.fetch(
                """
                SELECT * FROM interviews
                WHERE user_id = $1
                ORDER BY scheduled_at DESC
                LIMIT $2 OFFSET $3
                """,
                user_id, limit, offset,
            )
            return [Interview(**dict(row)) for row in rows], total

        return await self._execute_query(query, "Failed to fetch user interviews")


interview_dao = InterviewDAO()
