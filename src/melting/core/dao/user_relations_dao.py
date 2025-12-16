"""Data Access Object for user relationship junction tables"""
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict

# Valid pipeline statuses for company tracking
VALID_COMPANY_STATUSES = {
    "researching",
    "outreach_started",
    "in_conversation",
    "interviewing",
    "offer",
    "rejected",
    "paused",
}

# Valid priority values
VALID_PRIORITIES = {"low", "medium", "high"}

# Map status to timestamp column
STATUS_TIMESTAMP_MAP = {
    "outreach_started": "outreach_started_at",
    "in_conversation": "in_conversation_at",
    "interviewing": "interviewing_at",
    "offer": "closed_at",
    "rejected": "closed_at",
}


class UserRelationsDAO(BaseDAO):
    """DAO for user relationship junction tables (user_companies, user_jobs, user_contacts)"""

    # ============================================
    # USER-COMPANY RELATIONSHIPS
    # ============================================

    async def track_company(self, user_id: str, company_id: str, status: str = "researching", notes: Optional[str] = None) -> Dict[str, Any]:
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
        """Get all companies user is tracking with full company details"""
        async def query(conn):
            base_query = """
                SELECT
                    c.id,
                    c.name,
                    c.domain,
                    c.website,
                    c.industry,
                    c.company_size,
                    c.location,
                    c.description,
                    c.logo_url,
                    uc.status,
                    uc.notes,
                    uc.created_at as tracked_at
                FROM user_companies uc
                JOIN companies c ON c.id = uc.company_id
                WHERE uc.user_id = $1
            """
            if status:
                rows = await conn.fetch(
                    base_query + " AND uc.status = $2 ORDER BY uc.created_at DESC",
                    user_id, status
                )
            else:
                rows = await conn.fetch(
                    base_query + " ORDER BY uc.created_at DESC",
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
    # COMPANY TRACKING - PIPELINE METHODS
    # ============================================

    async def update_company_status(
        self,
        user_id: str,
        company_id: str,
        status: str
    ) -> Optional[Dict[str, Any]]:
        """
        Update company pipeline status with automatic timestamp tracking.

        Sets the appropriate timestamp column when status changes:
        - outreach_started -> outreach_started_at
        - in_conversation -> in_conversation_at
        - interviewing -> interviewing_at
        - offer/rejected -> closed_at
        """
        async def query(conn):
            # Build the update query with timestamp if applicable
            timestamp_col = STATUS_TIMESTAMP_MAP.get(status)

            if timestamp_col:
                row = await conn.fetchrow(
                    f"""
                    UPDATE user_companies
                    SET status = $3,
                        {timestamp_col} = COALESCE({timestamp_col}, NOW()),
                        updated_at = NOW()
                    WHERE user_id = $1 AND company_id = $2
                    RETURNING *
                    """,
                    user_id, company_id, status
                )
            else:
                row = await conn.fetchrow(
                    """
                    UPDATE user_companies
                    SET status = $3, updated_at = NOW()
                    WHERE user_id = $1 AND company_id = $2
                    RETURNING *
                    """,
                    user_id, company_id, status
                )

            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update company status")

    async def update_company_priority(
        self,
        user_id: str,
        company_id: str,
        priority: str
    ) -> Optional[Dict[str, Any]]:
        """Update company priority (low, medium, high)"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_companies
                SET priority = $3, updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                RETURNING *
                """,
                user_id, company_id, priority
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update company priority")

    async def update_interested_jobs(
        self,
        user_id: str,
        company_id: str,
        job_ids: List[str]
    ) -> Optional[Dict[str, Any]]:
        """Update the list of jobs the user is interested in at this company"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_companies
                SET interested_job_ids = $3::JSONB, updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                RETURNING *
                """,
                user_id, company_id, json.dumps(job_ids)
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update interested jobs")

    async def get_user_contacts_at_company(
        self,
        user_id: str,
        company_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts at a company that the user is tracking.
        Used for auto-update logic to determine company status.
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT uc.*, c.first_name, c.last_name, c.email, c.title
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                WHERE uc.user_id = $1 AND c.company_id = $2
                ORDER BY uc.created_at DESC
                """,
                user_id, company_id
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts at company")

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
            conditions = ["uc.user_id = $1"]
            params = [user_id]
            param_num = 2

            if status:
                conditions.append(f"uc.status = ${param_num}")
                params.append(status)
                param_num += 1

            if priority:
                conditions.append(f"uc.priority = ${param_num}")
                params.append(priority)
                param_num += 1

            where_clause = " AND ".join(conditions)

            # Add limit and offset
            params.append(limit)
            params.append(offset)

            rows = await conn.fetch(
                f"""
                SELECT
                    uc.*,
                    c.name as company_name,
                    c.website as company_website,
                    c.domain as company_domain,
                    c.logo_s3_key,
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
                WHERE {where_clause}
                ORDER BY
                    CASE uc.priority
                        WHEN 'high' THEN 1
                        WHEN 'medium' THEN 2
                        WHEN 'low' THEN 3
                    END,
                    uc.updated_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
                """,
                *params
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
            conditions = ["user_id = $1"]
            params = [user_id]
            param_num = 2

            if status:
                conditions.append(f"status = ${param_num}")
                params.append(status)
                param_num += 1

            if priority:
                conditions.append(f"priority = ${param_num}")
                params.append(priority)

            where_clause = " AND ".join(conditions)

            row = await conn.fetchrow(
                f"SELECT COUNT(*) as count FROM user_companies WHERE {where_clause}",
                *params
            )
            return row["count"]

        return await self._execute_query(query, "Failed to count pipeline companies")

    async def get_users_tracking_company(self, company_id: str) -> List[str]:
        """
        Get all user IDs tracking a specific company.

        Used for sending notifications when jobs are discovered.

        Args:
            company_id: Company UUID

        Returns:
            List of user IDs (strings)
        """
        async def query(conn):
            rows = await conn.fetch(
                "SELECT user_id FROM user_companies WHERE company_id = $1",
                company_id
            )
            return [str(row["user_id"]) for row in rows]

        return await self._execute_query(query, "Failed to get users tracking company")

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
        last_activity_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Add or update user-contact tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_contacts (user_id, contact_id, status, notes, last_activity_date, next_followup_date)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (user_id, contact_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    last_activity_date = EXCLUDED.last_activity_date,
                    next_followup_date = EXCLUDED.next_followup_date,
                    updated_at = NOW()
                RETURNING *
                """,
                user_id, contact_id, status, notes, last_activity_date, next_followup_date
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
        last_activity_date: Optional[datetime] = None,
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

            if last_activity_date is not None:
                update_fields.append(f"last_activity_date = ${param_num}")
                values.append(last_activity_date)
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

    # ============================================
    # INBOX MONITORING - FOLLOWUP TRACKING
    # ============================================

    async def get_tracked_contacts_by_statuses(
        self,
        user_id: str,
        statuses: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts for a user filtered by tracking statuses.

        Args:
            user_id: User UUID
            statuses: List of statuses to filter by (e.g., ["waiting_for_response"] or ["needs_reply"])

        Returns:
            List of user_contact records with contact info (email, name, company)
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    uc.user_id,
                    uc.contact_id,
                    uc.status,
                    uc.last_activity_date,
                    uc.next_followup_date,
                    uc.followup_count,
                    uc.notes,
                    uc.created_at,
                    uc.updated_at,
                    c.first_name,
                    c.last_name,
                    c.email as contact_email,
                    c.company_id,
                    comp.name as company_name
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                LEFT JOIN companies comp ON comp.id = c.company_id
                WHERE uc.user_id = $1 AND uc.status = ANY($2)
                ORDER BY uc.last_activity_date DESC NULLS LAST
                """,
                user_id, statuses
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked contacts by statuses")

    async def update_tracking_status(
        self,
        user_id: str,
        contact_id: str,
        status: str
    ) -> Optional[Dict[str, Any]]:
        """
        Update the tracking status for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: New status value

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET status = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, status
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update tracking status")

    async def update_followup_count(
        self,
        user_id: str,
        contact_id: str,
        count: int
    ) -> Optional[Dict[str, Any]]:
        """
        Set the followup_count for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            count: New followup count value

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, count
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update followup count")

    async def reset_followup_count(
        self,
        user_id: str,
        contact_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Reset followup_count to 0 (called when contact responds).

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = 0, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to reset followup count")

    async def get_contacts_with_tracking_info(
        self,
        user_id: str,
        statuses: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Get contacts with full tracking info for followup checking.

        Joins user_contacts + contacts + companies to provide all info
        needed for inbox monitoring and follow-up detection.

        Args:
            user_id: User UUID
            statuses: List of statuses to filter by

        Returns:
            List of dicts with contact_id, contact_name, company_name,
            status, last_activity_date, followup_count, email
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    uc.contact_id,
                    uc.status,
                    uc.last_activity_date,
                    uc.followup_count,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.company_id,
                    comp.name as company_name
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                LEFT JOIN companies comp ON comp.id = c.company_id
                WHERE uc.user_id = $1 AND uc.status = ANY($2)
                ORDER BY uc.last_activity_date DESC NULLS LAST
                """,
                user_id, statuses
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts with tracking info")

    async def increment_followup_count(
        self,
        user_id: str,
        contact_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Increment followup_count by 1 for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = COALESCE(followup_count, 0) + 1, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to increment followup count")

    async def update_last_activity_date(
        self,
        user_id: str,
        contact_id: str,
        activity_date: datetime
    ) -> Optional[Dict[str, Any]]:
        """
        Update the last_activity_date for a user-contact relationship.

        Called when user sends OR when contact replies.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            activity_date: The datetime of the activity

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET last_activity_date = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, activity_date
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update last activity date")


# Singleton instance
user_relations_dao = UserRelationsDAO()
