"""Data Access Object for user relationship junction tables"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.common.jsonb_utils import row_to_dict
from melting.core.dao.base_dao import BaseDAO


class UserRelationsDAO(BaseDAO):
    """DAO for user relationship junction tables (user_companies, user_jobs, user_contacts)"""

    # ============================================
    # USER-COMPANY RELATIONSHIPS
    # ============================================

    async def track_company(self, user_id: str, company_id: str, status: str = "interested", notes: Optional[str] = None) -> Dict[str, Any]:
        """Add or update user-company tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_companies (user_id, company_id, status, notes)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id, company_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    updated_at = NOW()
                RETURNING *
                """,
                user_id, company_id, status, notes
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to track company")

    async def untrack_company(self, user_id: str, company_id: str) -> bool:
        """Remove user-company tracking relationship"""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_companies WHERE user_id = $1 AND company_id = $2",
                user_id, company_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack company")

    async def update_company_tracking(self, user_id: str, company_id: str, status: Optional[str] = None, notes: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Update user-company tracking status or notes"""
        async def query(conn):
            update_fields = []
            values = [user_id, company_id]
            param_num = 3

            if status is not None:
                update_fields.append(f"status = ${param_num}")
                values.append(status)
                param_num += 1

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM user_companies WHERE user_id = $1 AND company_id = $2",
                    user_id, company_id
                )
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE user_companies
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update company tracking")

    async def get_user_companies(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all companies user is tracking, optionally filtered by status"""
        async def query(conn):
            if status:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_companies
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    """,
                    user_id, status
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM user_companies WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked companies")

    async def get_company_tracking(self, user_id: str, company_id: str) -> Optional[Dict[str, Any]]:
        """Get specific user-company tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_companies WHERE user_id = $1 AND company_id = $2",
                user_id, company_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch company tracking")

    async def is_tracking_company(self, user_id: str, company_id: str) -> bool:
        """Check if user is tracking a company"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT 1 FROM user_companies WHERE user_id = $1 AND company_id = $2",
                user_id, company_id
            )
            return row is not None

        return await self._execute_query(query, "Failed to check company tracking")

    # ============================================
    # USER-JOB RELATIONSHIPS
    # ============================================

    async def track_job(self, user_id: str, job_id: str, status: str = "interested", notes: Optional[str] = None, applied_at: Optional[datetime] = None) -> Dict[str, Any]:
        """Add or update user-job tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_jobs (user_id, job_id, status, notes, applied_at)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (user_id, job_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    applied_at = EXCLUDED.applied_at,
                    updated_at = NOW()
                RETURNING *
                """,
                user_id, job_id, status, notes, applied_at
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to track job")

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """Remove user-job tracking relationship"""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_jobs WHERE user_id = $1 AND job_id = $2",
                user_id, job_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack job")

    async def update_job_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        applied_at: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """Update user-job tracking status, notes, or applied_at"""
        async def query(conn):
            update_fields = []
            values = [user_id, job_id]
            param_num = 3

            if status is not None:
                update_fields.append(f"status = ${param_num}")
                values.append(status)
                param_num += 1

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if applied_at is not None:
                update_fields.append(f"applied_at = ${param_num}")
                values.append(applied_at)
                param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM user_jobs WHERE user_id = $1 AND job_id = $2",
                    user_id, job_id
                )
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE user_jobs
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update job tracking")

    async def get_user_jobs(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all jobs user is tracking, optionally filtered by status"""
        async def query(conn):
            if status:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_jobs
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    """,
                    user_id, status
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM user_jobs WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked jobs")

    async def get_job_tracking(self, user_id: str, job_id: str) -> Optional[Dict[str, Any]]:
        """Get specific user-job tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_jobs WHERE user_id = $1 AND job_id = $2",
                user_id, job_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch job tracking")

    async def is_tracking_job(self, user_id: str, job_id: str) -> bool:
        """Check if user is tracking a job"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT 1 FROM user_jobs WHERE user_id = $1 AND job_id = $2",
                user_id, job_id
            )
            return row is not None

        return await self._execute_query(query, "Failed to check job tracking")

    # ============================================
    # USER-CONTACT RELATIONSHIPS
    # ============================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Add or update user-contact tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_contacts (user_id, contact_id, status, notes, last_contact_date, next_followup_date)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (user_id, contact_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    last_contact_date = EXCLUDED.last_contact_date,
                    next_followup_date = EXCLUDED.next_followup_date,
                    updated_at = NOW()
                RETURNING *
                """,
                user_id, contact_id, status, notes, last_contact_date, next_followup_date
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to track contact")

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """Remove user-contact tracking relationship"""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack contact")

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_contact_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """Update user-contact tracking status, notes, or dates"""
        async def query(conn):
            update_fields = []
            values = [user_id, contact_id]
            param_num = 3

            if status is not None:
                update_fields.append(f"status = ${param_num}")
                values.append(status)
                param_num += 1

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if last_contact_date is not None:
                update_fields.append(f"last_contact_date = ${param_num}")
                values.append(last_contact_date)
                param_num += 1

            if next_followup_date is not None:
                update_fields.append(f"next_followup_date = ${param_num}")
                values.append(next_followup_date)
                param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                    user_id, contact_id
                )
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE user_contacts
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update contact tracking")

    async def get_user_contacts(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all contacts user is tracking, optionally filtered by status"""
        async def query(conn):
            if status:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    """,
                    user_id, status
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM user_contacts WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked contacts")

    async def get_contact_tracking(self, user_id: str, contact_id: str) -> Optional[Dict[str, Any]]:
        """Get specific user-contact tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact tracking")

    async def is_tracking_contact(self, user_id: str, contact_id: str) -> bool:
        """Check if user is tracking a contact"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT 1 FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return row is not None

        return await self._execute_query(query, "Failed to check contact tracking")

    async def get_contacts_needing_followup(self, user_id: str, before_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """
        Get contacts with upcoming or overdue followup dates.

        Args:
            user_id: User ID
            before_date: Get contacts with followup dates before this date (defaults to NOW)

        Returns:
            List of user_contact relationship dicts
        """
        async def query(conn):
            if before_date:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND next_followup_date IS NOT NULL AND next_followup_date <= $2
                    ORDER BY next_followup_date ASC
                    """,
                    user_id, before_date
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND next_followup_date IS NOT NULL AND next_followup_date <= NOW()
                    ORDER BY next_followup_date ASC
                    """,
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts needing followup")


# Singleton instance
user_relations_dao = UserRelationsDAO()
