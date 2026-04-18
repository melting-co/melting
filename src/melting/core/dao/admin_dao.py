"""
Admin DAO - manages admin-related data.

V2 Design:
- Applications: User onboarding waitlist (keep as-is from V1)
- Admin queries: Platform stats computed from existing tables

Tables accessed:
- applications (onboarding waitlist)
- companies, jobs, contacts, users (for aggregated stats)

Note: daily_intelligence_reports table is DROPPED for V2.
Company signals moved to companies.signals JSONB.
Admin metrics computed on-demand from existing tables.
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import Application
from melting.core.utils.jsonb_utils import row_to_dict


class AdminDAO(BaseDAO):
    """Data access for admin operations."""

    # =========================================================================
    # APPLICATIONS (Onboarding Waitlist)
    # =========================================================================

    async def create_application(
        self,
        email: str,
        name: str,
        job_search_stage: str,
        urgency: str,
        current_status: str,
        linkedin_url: Optional[str] = None,
        referral_source: Optional[str] = None,
        additional_info: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Application:
        """Insert new onboarding application into waitlist."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO signup_applications (
                    email, name, linkedin_url, job_search_stage, urgency,
                    current_status, referral_source, additional_info,
                    ip_address, status, created_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'pending', NOW())
                RETURNING *
                """,
                email,
                name,
                linkedin_url,
                job_search_stage,
                urgency,
                current_status,
                referral_source,
                additional_info,
                ip_address,
            )
            return Application(**dict(row))

        return await self._execute_query(query, "Failed to create application")

    async def get_application(self, application_id: str) -> Optional[Application]:
        """Fetch single application by UUID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM signup_applications WHERE id = $1",
                application_id,
            )
            return Application(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch application")

    async def get_application_by_email(self, email: str) -> Optional[Application]:
        """Fetch application by email (case-insensitive)."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM signup_applications WHERE LOWER(email) = LOWER($1)",
                email,
            )
            return Application(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch application by email")

    async def get_applications(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Application]:
        """Fetch applications with optional status filter."""

        async def query(conn):
            conditions = []
            params = []
            param_idx = 1

            if status:
                conditions.append(f"status = ${param_idx}")
                params.append(status)
                param_idx += 1

            params.extend([limit, offset])

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""  # noqa: S608 — hardcoded conditions

            rows = await conn.fetch(
                f"""
                SELECT * FROM signup_applications
                {where_clause}
                ORDER BY created_at DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,  # noqa: S608 — conditions built from hardcoded strings
                *params,
            )
            return [Application(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch applications")

    async def get_applications_count(self, status: Optional[str] = None) -> int:
        """Count applications with optional status filter."""

        async def query(conn):
            if status:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM signup_applications WHERE status = $1",
                    status,
                )
            else:
                count = await conn.fetchval("SELECT COUNT(*) FROM signup_applications")
            return count or 0

        return await self._execute_query(query, "Failed to count applications")

    async def update_application(
        self,
        application_id: str,
        status: Optional[str] = None,
        admin_notes: Optional[str] = None,
        reviewed_by: Optional[str] = None,
    ) -> Optional[Application]:
        """Apply partial updates to application (status, notes, reviewer)."""

        async def query(conn):
            # Use COALESCE to conditionally update fields
            # reviewed_at and reviewed_by are set when status changes
            row = await conn.fetchrow(
                """
                UPDATE signup_applications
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
                reviewed_by,
            )
            return Application(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update application")

    async def exists_by_email(self, email: str) -> bool:
        """Check if application with email already exists."""

        async def query(conn):
            count = await conn.fetchval(
                "SELECT COUNT(*) FROM signup_applications WHERE LOWER(email) = LOWER($1)",
                email,
            )
            return count > 0

        return await self._execute_query(query, "Failed to check application existence")

    # =========================================================================
    # ADMIN QUERIES (Computed from existing tables)
    # =========================================================================

    async def get_platform_stats(self) -> Dict[str, Any]:
        """Aggregate platform-wide statistics from existing tables."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    (SELECT COUNT(*) FROM users WHERE is_active = TRUE) as total_users,
                    (SELECT COUNT(*) FROM companies) as total_companies,
                    (SELECT COUNT(*) FROM jobs WHERE is_active = TRUE) as total_active_jobs,
                    (SELECT COUNT(*) FROM contacts) as total_contacts,
                    (SELECT COUNT(*) FROM signup_applications WHERE status = 'pending') as pending_applications,
                    (SELECT COUNT(*) FROM companies WHERE enriched_at IS NOT NULL) as enriched_companies,
                    (SELECT COUNT(*) FROM jobs WHERE discovered_at >= NOW() - INTERVAL '7 days') as jobs_last_7_days,
                    (SELECT COUNT(*) FROM companies WHERE created_at >= NOW() - INTERVAL '7 days') as companies_last_7_days
                """
            )
            return row_to_dict(row) if row else {}

        return await self._execute_query(query, "Failed to fetch platform stats")

    async def get_problematic_scrapes(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Fetch companies with failed job scrapes for admin review."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    id,
                    name,
                    domain,
                    career_page_url,
                    jobs_scrape_status,
                    jobs_scrape_error,
                    last_jobs_scrape_at,
                    updated_at
                FROM companies
                WHERE jobs_scrape_status = 'failed'
                ORDER BY last_jobs_scrape_at DESC NULLS LAST
                LIMIT $1
                """,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch problematic scrapes")

    async def get_news_discovery_failures(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Fetch companies with failed news discovery for admin review."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    id,
                    name,
                    domain,
                    blog_url,
                    news_status,
                    news_error,
                    news_updated_at,
                    updated_at
                FROM companies
                WHERE news_status = 'failed'
                ORDER BY news_updated_at DESC NULLS LAST
                LIMIT $1
                """,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch news discovery failures")

    async def get_contact_search_failures(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Fetch companies with failed contact searches for admin review."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    id,
                    name,
                    domain,
                    contact_search_status,
                    contact_search_error,
                    last_contact_search_at,
                    updated_at
                FROM companies
                WHERE contact_search_status = 'failed'
                ORDER BY last_contact_search_at DESC NULLS LAST
                LIMIT $1
                """,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contact search failures")

    async def get_sourcing_stats(self, days: int = 30) -> Dict[str, Any]:
        """Aggregate sourcing pipeline metrics over a period."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    (SELECT COUNT(*) FROM companies
                     WHERE created_at >= NOW() - make_interval(days => $1)) as companies_discovered,
                    (SELECT COUNT(*) FROM companies
                     WHERE enriched_at >= NOW() - make_interval(days => $1)) as companies_enriched,
                    (SELECT COUNT(*) FROM jobs
                     WHERE discovered_at >= NOW() - make_interval(days => $1)) as jobs_discovered,
                    (SELECT COUNT(*) FROM contacts
                     WHERE discovered_at >= NOW() - make_interval(days => $1)) as contacts_discovered,
                    (SELECT COUNT(*) FROM companies
                     WHERE jobs_scrape_status = 'failed'
                       AND last_jobs_scrape_at >= NOW() - make_interval(days => $1)) as scrape_failures,
                    (SELECT COUNT(*) FROM companies
                     WHERE contact_search_status = 'failed'
                       AND last_contact_search_at >= NOW() - make_interval(days => $1)) as contact_search_failures
                """,
                days,
            )
            return row_to_dict(row) if row else {}

        return await self._execute_query(query, "Failed to fetch sourcing stats")

    async def get_agent_spend_summary(self) -> list:
        """Get per-user agent spend summary (joins agent_runs + users)."""
        async def query(conn):
            rows = await conn.fetch(
                """SELECT ar.user_id, u.email, u.credit_balance_cents,
                          COUNT(*) AS run_count,
                          ROUND(SUM(ar.total_cost_cents))::INTEGER AS total_spent_cents
                   FROM agent_runs ar
                   JOIN users u ON ar.user_id = u.id
                   GROUP BY ar.user_id, u.email, u.credit_balance_cents
                   ORDER BY total_spent_cents DESC"""
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get agent spend summary")


admin_dao = AdminDAO()
