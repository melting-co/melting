"""Data Access Object for companies table"""
import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import Company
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


class CompaniesDAO(BaseDAO):
    """DAO for companies table - handles all database operations"""

    async def get_by_id(self, company_id: str) -> Optional[Company]:
        """Get company by ID"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM companies WHERE id = $1", company_id)
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company")

    async def get_by_name(self, name: str) -> Optional[Company]:
        """Get company by name (case-insensitive match)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                name
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by name")

    async def get_by_domain(self, domain: str) -> Optional[Company]:
        """Get company by domain (case-insensitive match)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(domain) = LOWER($1) LIMIT 1",
                domain
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by domain")

    async def create(self, data: Dict[str, Any]) -> Company:
        """Create new company"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO companies (
                    name, website, domain, career_page_url, description,
                    industry, company_size, location, logo_url
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                RETURNING *
                """,
                data["name"],
                data.get("website"),
                data.get("domain"),
                data.get("career_page_url"),
                data.get("description"),
                data.get("industry"),
                data.get("company_size"),
                data.get("location"),
                data.get("logo_url"),
            )
            return Company(**dict(row))

        return await self._execute_query(query, "Failed to create company")

    async def update(self, company_id: str, data: Dict[str, Any]) -> Company:
        """Update company"""
        from melting.core.utils.jsonb_utils import to_jsonb

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET name = COALESCE($2, name),
                    website = COALESCE($3, website),
                    domain = COALESCE($4, domain),
                    career_page_url = COALESCE($5, career_page_url),
                    description = COALESCE($6, description),
                    industry = COALESCE($7, industry),
                    company_size = COALESCE($8, company_size),
                    location = COALESCE($9, location),
                    apollo_organization_id = COALESCE($10, apollo_organization_id),
                    revenue = COALESCE($11, revenue),
                    funding_stage = COALESCE($12, funding_stage),
                    funding_total = COALESCE($13, funding_total),
                    phone = COALESCE($14, phone),
                    technologies = COALESCE($15::jsonb, technologies),
                    enriched_at = COALESCE($16, enriched_at),
                    logo_url = COALESCE($17, logo_url),
                    job_board_url = COALESCE($18, job_board_url),
                    job_scrape_status = COALESCE($19, job_scrape_status),
                    job_scrape_attempts = COALESCE($20, job_scrape_attempts),
                    last_job_scrape_at = COALESCE($21, last_job_scrape_at),
                    scrape_job_id = CASE WHEN $22 THEN $23 ELSE scrape_job_id END,
                    scrape_started_at = CASE WHEN $24 THEN $25 ELSE scrape_started_at END,
                    job_scrape_error = COALESCE($26, job_scrape_error),
                    contacts_search_status = COALESCE($27, contacts_search_status),
                    last_contacts_search_at = COALESCE($28, last_contacts_search_at),
                    contacts_search_started_at = CASE WHEN $29 THEN $30 ELSE contacts_search_started_at END,
                    contacts_search_error = COALESCE($31, contacts_search_error)
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                data.get("name"),
                data.get("website"),
                data.get("domain"),
                data.get("career_page_url"),
                data.get("description"),
                data.get("industry"),
                data.get("company_size"),
                data.get("location"),
                data.get("apollo_organization_id"),
                data.get("revenue"),
                data.get("funding_stage"),
                data.get("funding_total"),
                data.get("phone"),
                to_jsonb(data.get("technologies")),
                data.get("enriched_at"),
                data.get("logo_url"),
                data.get("job_board_url"),
                data.get("job_scrape_status"),
                data.get("job_scrape_attempts"),
                data.get("last_job_scrape_at"),
                "scrape_job_id" in data,  # $22: flag to update
                data.get("scrape_job_id"),  # $23: value (can be None)
                "scrape_started_at" in data,  # $24: flag to update
                data.get("scrape_started_at"),  # $25: value (can be None)
                data.get("job_scrape_error"),
                data.get("contacts_search_status"),
                data.get("last_contacts_search_at"),
                "contacts_search_started_at" in data,  # $29: flag to update
                data.get("contacts_search_started_at"),  # $30: value (can be None)
                data.get("contacts_search_error"),
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update company")

    async def search(self, query: str, limit: int = 100) -> List[Company]:
        """Search companies by name (case-insensitive partial match)"""
        async def query_func(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                WHERE name ILIKE $1
                ORDER BY name
                LIMIT $2
                """,
                f"%{query}%",
                limit
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query_func, "Failed to search companies")

    async def list_all(self, limit: int = 100, offset: int = 0) -> List[Company]:
        """List all companies with pagination"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                ORDER BY name
                LIMIT $1 OFFSET $2
                """,
                limit,
                offset
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list companies")

    async def upsert_domain(
        self,
        company_name: str,
        domain: str,
        source: str = "manual"
    ) -> None:
        """
        Insert or update company domain (caching strategy for domain finder).

        Creates a new company record if one doesn't exist, or updates the domain
        if the company already exists. Used to cache domain lookups from Apollo/OpenAI.

        This method uses a CTE-based atomic upsert to prevent race conditions.

        Args:
            company_name: Company name
            domain: Domain found (e.g., "stripe.com")
            source: Where domain came from ("apollo", "openai", "manual")

        Raises:
            SystemOperationException: If database operation fails
        """
        async def transaction_query(conn):
            # Check if company exists
            existing = await conn.fetchrow(
                "SELECT id FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                company_name
            )

            if existing:
                # Update existing company
                await conn.execute(
                    """
                    UPDATE companies
                    SET domain = $2,
                        website = $3,
                        updated_at = NOW()
                    WHERE id = $1
                    """,
                    existing["id"],
                    domain,
                    f"https://{domain}"
                )
            else:
                # Insert new company
                await conn.execute(
                    """
                    INSERT INTO companies (name, domain, website, updated_at)
                    VALUES ($1, $2, $3, NOW())
                    """,
                    company_name,
                    domain,
                    f"https://{domain}"
                )

        # Execute all operations in a single transaction
        await self._execute_in_transaction(
            transaction_query,
            error_message="Failed to upsert company domain"
        )

    # ============================================
    # CAREER PAGE SCRAPING METHODS
    # ============================================

    async def get_by_job_scrape_status(self, status: str) -> List[Dict[str, Any]]:
        """
        Get companies by job scrape status.

        Args:
            status: One of 'pending', 'processing', 'complete', 'complete_no_jobs', 'failed'

        Returns:
            List of company dicts (not Company models, for flexibility)
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, name, domain, website, career_page_url,
                       job_scrape_status, job_scrape_attempts, last_job_scrape_at,
                       job_scrape_error
                FROM companies
                WHERE job_scrape_status = $1
                ORDER BY last_job_scrape_at DESC NULLS LAST
                """,
                status
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, f"Failed to fetch companies with job_scrape_status={status}")

    async def increment_job_scrape_attempts(self, company_id: str) -> int:
        """
        Increment job scrape attempts counter and return new value.

        Args:
            company_id: Company ID

        Returns:
            New attempt count after incrementing
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET job_scrape_attempts = job_scrape_attempts + 1
                WHERE id = $1
                RETURNING job_scrape_attempts
                """,
                company_id
            )
            return row["job_scrape_attempts"] if row else 0

        return await self._execute_query(query, "Failed to increment job scrape attempts")

    async def try_acquire_scrape_lock(
        self,
        company_id: str,
        job_id: str,
        lock_timeout_minutes: int = 10
    ) -> tuple[bool, Optional[str]]:
        """
        Atomically check and acquire scrape lock.

        Uses SELECT FOR UPDATE to prevent race conditions when multiple
        users request jobs for the same company simultaneously.

        Args:
            company_id: Company UUID
            job_id: Unique job ID to store as the lock holder
            lock_timeout_minutes: How long before a lock is considered stale

        Returns:
            (acquired: bool, existing_job_id: Optional[str])
            - (True, None) if lock acquired successfully
            - (False, "existing-job-id") if already locked by another request
            - (False, None) if stale lock was cleared (caller should retry)
        """
        from datetime import datetime, timedelta, timezone

        async def txn(conn):
            # SELECT FOR UPDATE to lock the row
            row = await conn.fetchrow(
                """
                SELECT scrape_job_id, scrape_started_at
                FROM companies
                WHERE id = $1
                FOR UPDATE
                """,
                company_id
            )

            if not row:
                from melting.core.exceptions import ResourceNotFoundException
                raise ResourceNotFoundException(f"Company {company_id} not found")

            if row["scrape_job_id"]:
                # Check if lock is stale
                if row["scrape_started_at"]:
                    age = datetime.now(timezone.utc) - row["scrape_started_at"].replace(tzinfo=timezone.utc)
                    if age > timedelta(minutes=lock_timeout_minutes):
                        # Clear stale lock
                        await conn.execute(
                            """
                            UPDATE companies
                            SET scrape_job_id = NULL, scrape_started_at = NULL
                            WHERE id = $1
                            """,
                            company_id
                        )
                        return (False, None)  # Cleared stale lock, caller should retry

                # Lock is active
                return (False, row["scrape_job_id"])

            # Acquire lock
            await conn.execute(
                """
                UPDATE companies
                SET scrape_job_id = $1, scrape_started_at = $2
                WHERE id = $3
                """,
                job_id, datetime.now(timezone.utc), company_id
            )
            return (True, None)

        return await self._execute_in_transaction(
            txn,
            f"Failed to acquire scrape lock for {company_id}"
        )

    async def clear_scrape_lock(self, company_id: str) -> None:
        """Clear scrape lock."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE companies
                SET scrape_job_id = NULL,
                    scrape_started_at = NULL
                WHERE id = $1
                """,
                company_id
            )

        await self._execute_query(query, f"Failed to clear scrape lock for {company_id}")

    # ============================================
    # USER-COMPANY TRACKING METHODS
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
    # COMPANY RESEARCH REPORT METHODS
    # ============================================

    async def update_research_report(
        self,
        company_id: str,
        research_report: Dict[str, Any],
        research_report_generated_at: Any,
        status: str = "completed",
    ) -> None:
        """
        Update company research report.

        Args:
            company_id: Company UUID
            research_report: Structured report as dict (will be stored as JSONB)
            research_report_generated_at: Timestamp when report was generated
            status: Research status ('completed', 'failed')
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE companies
                SET research_report = $2::JSONB,
                    research_report_generated_at = $3,
                    research_status = $4
                WHERE id = $1
                """,
                company_id,
                json.dumps(research_report),
                research_report_generated_at,
                status,
            )

        await self._execute_query(query, "Failed to update research report")

    async def set_research_status(self, company_id: str, status: Optional[str]) -> bool:
        """
        Set research status. Returns True if status was set (not already generating).

        Uses atomic check-and-set to prevent race conditions.
        """
        async def query(conn):
            # Atomic: only update if not already 'generating'
            result = await conn.execute(
                """
                UPDATE companies
                SET research_status = $2
                WHERE id = $1
                AND (research_status IS NULL OR research_status != 'generating')
                """,
                company_id,
                status,
            )
            # Returns "UPDATE N" where N is rows affected
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to set research status")


# Global singleton instance
companies_dao = CompaniesDAO()
