"""
Company Tracking DAO - manages user's company tracking state.

V2 Design:
- Tracks user's subjective interest in companies
- NO derived status (interviewing, has_offer, etc.) - that's computed from job_tracking

Tables accessed:
- company_tracking (user's relationship with companies)
"""

from typing import Any, Dict, List, Optional

from melting_v2.core.dao.base_dao import BaseDAO
from melting_v2.core.dao.models import CompanyTracking
from melting_v2.core.utils.jsonb_utils import row_to_dict


# Valid interest levels
INTEREST_LEVELS = {"interested", "priority", "paused", "not_interested"}


class CompanyTrackingDAO(BaseDAO):
    """Data access for user-company tracking."""

    async def track_company(
        self,
        user_id: str,
        company_id: str,
        interest_level: str = "interested",
        notes: Optional[str] = None,
    ) -> CompanyTracking:
        """
        Add company to user's tracking or update if already tracked.

        Uses upsert to handle race conditions.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO company_tracking (user_id, company_id, interest_level, notes)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id, company_id) DO UPDATE SET
                    interest_level = EXCLUDED.interest_level,
                    notes = COALESCE(EXCLUDED.notes, company_tracking.notes),
                    updated_at = NOW()
                RETURNING *
                """,
                user_id,
                company_id,
                interest_level,
                notes,
            )
            return CompanyTracking(**dict(row))

        return await self._execute_query(query, "Failed to track company")

    async def untrack_company(self, user_id: str, company_id: str) -> bool:
        """
        Remove company from user's tracking.

        Returns:
            True if company was untracked, False if not found
        """

        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM company_tracking
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id,
                company_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack company")

    async def update_tracking(
        self,
        user_id: str,
        company_id: str,
        interest_level: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Optional[CompanyTracking]:
        """Update company tracking fields. Allows explicit None for notes to clear."""

        async def query(conn):
            update_fields = []
            values = [user_id, company_id]
            param_num = 3

            if interest_level is not None:
                update_fields.append(f"interest_level = ${param_num}")
                values.append(interest_level)
                param_num += 1

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    """
                    SELECT * FROM company_tracking
                    WHERE user_id = $1 AND company_id = $2
                    """,
                    user_id,
                    company_id,
                )
                return CompanyTracking(**dict(row)) if row else None

            # noqa: SQL-safe - field names hardcoded above
            query_str = f"""
                UPDATE company_tracking
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return CompanyTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update company tracking")

    async def get_tracked_company(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[CompanyTracking]:
        """Get tracking record for a single company."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM company_tracking
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id,
                company_id,
            )
            return CompanyTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company tracking")

    async def is_tracking_company(self, user_id: str, company_id: str) -> bool:
        """Check if user is tracking a company."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT 1 FROM company_tracking
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id,
                company_id,
            )
            return row is not None

        return await self._execute_query(query, "Failed to check company tracking")

    async def get_tracked_companies(
        self,
        user_id: str,
        interest_level: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked companies with full company details.

        Returns dicts with both tracking fields and company fields joined.
        """

        async def query(conn):
            conditions = ["ct.user_id = $1"]
            params = [user_id]
            param_idx = 2

            if interest_level:
                conditions.append(f"ct.interest_level = ${param_idx}")
                params.append(interest_level)
                param_idx += 1

            params.extend([limit, offset])

            # noqa: SQL-safe - conditions built from hardcoded strings
            rows = await conn.fetch(
                f"""
                SELECT
                    ct.user_id,
                    ct.company_id,
                    ct.interest_level,
                    ct.notes,
                    ct.tracked_at,
                    ct.updated_at,
                    c.name,
                    c.domain,
                    c.website,
                    c.industry,
                    c.company_size,
                    c.location,
                    c.logo_url,
                    c.description
                FROM company_tracking ct
                JOIN companies c ON c.id = ct.company_id
                WHERE {' AND '.join(conditions)}
                ORDER BY ct.updated_at DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,
                *params,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked companies")

    async def get_tracked_companies_count(self, user_id: str) -> Dict[str, int]:
        """
        Get counts grouped by interest level.

        Returns:
            Dict with interest_level as keys and counts as values
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT interest_level, COUNT(*) as count
                FROM company_tracking
                WHERE user_id = $1
                GROUP BY interest_level
                """,
                user_id,
            )
            return {row["interest_level"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to get tracking counts")

    async def get_users_tracking_company(self, company_id: str) -> List[str]:
        """
        Get all user IDs tracking a specific company.

        Used for notifications when company data changes.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT user_id FROM company_tracking
                WHERE company_id = $1
                """,
                company_id,
            )
            return [str(row["user_id"]) for row in rows]

        return await self._execute_query(query, "Failed to get users tracking company")

    async def get_priority_companies(self, user_id: str) -> List[Dict[str, Any]]:
        """Get companies marked as priority with full details."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ct.company_id,
                    ct.notes,
                    ct.tracked_at,
                    c.name,
                    c.domain,
                    c.logo_url
                FROM company_tracking ct
                JOIN companies c ON c.id = ct.company_id
                WHERE ct.user_id = $1 AND ct.interest_level = 'priority'
                ORDER BY ct.updated_at DESC
                """,
                user_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get priority companies")


# Singleton instance
company_tracking_dao = CompanyTrackingDAO()
