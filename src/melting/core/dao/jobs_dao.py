"""Data Access Object for jobs table"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import Job
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict


class JobsDAO(BaseDAO):
    """DAO for jobs table - handles all database operations"""

    async def get_by_id(self, job_id: str) -> Optional[Job]:
        """Get job by ID"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job")

    async def get_by_external_id(self, external_id: str, scraper_source: str) -> Optional[Job]:
        """
        Get job by external_id and scraper_source.
        Used for deduplication when scraping from external job boards.

        Args:
            external_id: External job ID (e.g., Greenhouse job ID "12345")
            scraper_source: Job source ('greenhouse', 'lever', 'ashby', etc.)

        Returns:
            Job model or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM jobs
                WHERE external_id = $1 AND scraper_source = $2
                """,
                external_id,
                scraper_source
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job by external ID")

    async def get_by_company_and_url(self, company_id: str, application_url: str) -> Optional[Job]:
        """
        Get job by company_id and application_url.
        Used for deduplication - this is the unique constraint on the jobs table.

        Args:
            company_id: Company UUID
            application_url: Job application URL

        Returns:
            Job model or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM jobs
                WHERE company_id = $1 AND application_url = $2
                """,
                company_id,
                application_url
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job by company and URL")

    async def get_by_ids(self, job_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Get multiple jobs by their IDs.

        Args:
            job_ids: List of job UUIDs

        Returns:
            List of job dicts (not Job models for flexibility)
        """
        if not job_ids:
            return []

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM jobs
                WHERE id = ANY($1::uuid[])
                """,
                job_ids
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch jobs by IDs")

    async def create(self, data: Dict[str, Any]) -> Job:
        """Create new job"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO jobs (
                    company_id, title, location, role_type, seniority_level,
                    employment_type, remote_policy, salary_min, salary_max,
                    salary_currency, description, requirements, benefits,
                    raw_html_temp, markdown_temp, application_url, posted_date,
                    scraper_source, external_id, scraper_metadata, raw_data
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)
                RETURNING *
                """,
                data["company_id"],
                data["title"],
                data.get("location"),
                data.get("role_type"),
                data.get("seniority_level"),
                data.get("employment_type"),
                data.get("remote_policy"),
                data.get("salary_min"),
                data.get("salary_max"),
                data.get("salary_currency", "USD"),  # noqa: ignore principle linter  # DB DEFAULT only applies when column omitted, not when NULL passed
                data.get("description"),
                data.get("requirements"),
                data.get("benefits"),
                data.get("raw_html_temp"),
                data.get("markdown_temp"),
                data["application_url"],
                data.get("posted_date"),
                data.get("scraper_source"),
                data.get("external_id"),
                dict_to_jsonb(data.get("scraper_metadata")),
                dict_to_jsonb(data.get("raw_data"))
            )
            return Job(**dict(row))

        return await self._execute_query(query, "Failed to create job")

    async def update(self, job_id: str, data: Dict[str, Any]) -> Optional[Job]:
        """Update an existing job"""
        async def query(conn):
            # Build dynamic UPDATE query based on provided fields
            update_fields = []
            values = [job_id]
            param_num = 2

            for field, value in data.items():
                if field in ['id', 'created_at']:  # Skip immutable fields
                    continue

                # Handle JSONB fields
                if field in ['scraper_metadata', 'raw_data']:
                    value = dict_to_jsonb(value)

                update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                # No fields to update
                return await self.get_by_id(job_id)

            query_str = f"""
                UPDATE jobs
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update job")

    async def bulk_upsert(self, jobs_data: List[Dict[str, Any]]) -> List[Job]:
        """Bulk upsert jobs (insert or update if exists)"""
        async def query(conn):
            rows = []
            for data in jobs_data:
                row = await conn.fetchrow(
                    """
                    INSERT INTO jobs (
                        company_id, title, location, role_type, seniority_level,
                        employment_type, remote_policy, salary_min, salary_max,
                        salary_currency, description, requirements, benefits,
                        raw_html_temp, markdown_temp, application_url, posted_date,
                        scraper_source, external_id, scraper_metadata, raw_data
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)
                    ON CONFLICT (company_id, application_url)
                    DO UPDATE SET
                        title = EXCLUDED.title,
                        location = EXCLUDED.location,
                        role_type = EXCLUDED.role_type,
                        seniority_level = EXCLUDED.seniority_level,
                        employment_type = EXCLUDED.employment_type,
                        remote_policy = EXCLUDED.remote_policy,
                        salary_min = EXCLUDED.salary_min,
                        salary_max = EXCLUDED.salary_max,
                        description = EXCLUDED.description,
                        requirements = EXCLUDED.requirements,
                        benefits = EXCLUDED.benefits,
                        raw_html_temp = EXCLUDED.raw_html_temp,
                        markdown_temp = EXCLUDED.markdown_temp,
                        scraper_source = EXCLUDED.scraper_source,
                        external_id = EXCLUDED.external_id,
                        scraper_metadata = EXCLUDED.scraper_metadata,
                        raw_data = EXCLUDED.raw_data,
                        is_active = TRUE,
                        scraped_at = NOW()
                    RETURNING *
                    """,
                    data["company_id"],
                    data["title"],
                    data.get("location"),
                    data.get("role_type"),
                    data.get("seniority_level"),
                    data.get("employment_type"),
                    data.get("remote_policy"),
                    data.get("salary_min"),
                    data.get("salary_max"),
                    data.get("salary_currency", "USD"),  # noqa: ignore principle linter  # DB DEFAULT only applies when column omitted, not when NULL passed
                    data.get("description"),
                    data.get("requirements"),
                    data.get("benefits"),
                    data.get("raw_html_temp"),
                    data.get("markdown_temp"),
                    data["application_url"],
                    data.get("posted_date"),
                    data.get("scraper_source"),
                    data.get("external_id"),
                    dict_to_jsonb(data.get("scraper_metadata")),
                    dict_to_jsonb(data.get("raw_data"))
                )
                rows.append(row)

            return [Job(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to bulk upsert jobs")

    async def search(
        self,
        company_id: Optional[str] = None,
        title: Optional[str] = None,
        location: Optional[str] = None,
        role_type: Optional[str] = None,
        is_active: bool = True,
        scraped_after: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Job]:
        """Search jobs with filters"""
        async def query(conn):
            # Build dynamic query
            conditions = []
            params = []
            param_count = 1

            if company_id:
                conditions.append(f"company_id = ${param_count}")
                params.append(company_id)
                param_count += 1

            if title:
                conditions.append(f"title ILIKE ${param_count}")
                params.append(f"%{title}%")
                param_count += 1

            if location:
                conditions.append(f"location ILIKE ${param_count}")
                params.append(f"%{location}%")
                param_count += 1

            if role_type:
                conditions.append(f"role_type = ${param_count}")
                params.append(role_type)
                param_count += 1

            if scraped_after:
                conditions.append(f"scraped_at >= ${param_count}")
                params.append(scraped_after)
                param_count += 1

            conditions.append(f"is_active = ${param_count}")
            params.append(is_active)
            param_count += 1

            where_clause = " AND ".join(conditions) if conditions else "TRUE"

            query_str = f"""
                SELECT * FROM jobs
                WHERE {where_clause}
                ORDER BY posted_date DESC NULLS LAST, created_at DESC
                LIMIT ${param_count} OFFSET ${param_count + 1}
            """
            params.extend([limit, offset])

            rows = await conn.fetch(query_str, *params)
            return [Job(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to search jobs")

    async def get_active_by_company_with_tracking(
        self,
        company_id: str,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all active jobs for a company with user tracking status.

        Returns jobs with additional fields:
        - is_tracked: bool (True if user is tracking this job)
        - tracking_status: str | None (status from user_jobs table)

        Args:
            company_id: Company UUID
            user_id: User UUID (for tracking status). If None, returns is_tracked=False for all.

        Returns:
            List of job dicts with tracking fields
        """
        async def query(conn):
            if user_id:
                rows = await conn.fetch(
                    """
                    SELECT
                        j.*,
                        CASE WHEN uj.user_id IS NOT NULL THEN TRUE ELSE FALSE END as is_tracked,
                        uj.status as tracking_status
                    FROM jobs j
                    LEFT JOIN user_jobs uj ON j.id = uj.job_id AND uj.user_id = $2
                    WHERE j.company_id = $1 AND j.is_active = TRUE
                    ORDER BY j.posted_date DESC NULLS LAST, j.created_at DESC
                    """,
                    company_id,
                    user_id
                )
            else:
                # No user - skip tracking join
                rows = await conn.fetch(
                    """
                    SELECT
                        j.*,
                        FALSE as is_tracked,
                        NULL as tracking_status
                    FROM jobs j
                    WHERE j.company_id = $1 AND j.is_active = TRUE
                    ORDER BY j.posted_date DESC NULLS LAST, j.created_at DESC
                    """,
                    company_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch jobs with tracking status")

    async def search_by_title_keywords(
        self,
        company_id: str,
        keywords: List[str],
        user_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Search jobs by title keywords (OR match).

        Used by hunt feature to filter jobs by function (e.g., engineering roles).

        Args:
            company_id: Company UUID
            keywords: List of keywords to match in title (e.g., ["engineer", "developer"])
            user_id: User UUID (for tracking status)
            limit: Maximum number of results

        Returns:
            List of job dicts matching any keyword, with tracking status
        """
        async def query(conn):
            # Build OR conditions for each keyword
            conditions = []
            params = [company_id]
            param_idx = 2

            for keyword in keywords:
                conditions.append(f"title ILIKE ${param_idx}")
                params.append(f"%{keyword}%")
                param_idx += 1

            if not conditions:
                return []

            keyword_condition = ' OR '.join(conditions)

            if user_id:
                params.append(user_id)
                user_param_idx = param_idx
                param_idx += 1
                params.append(limit)

                rows = await conn.fetch(
                    f"""
                    SELECT
                        j.*,
                        CASE WHEN uj.user_id IS NOT NULL THEN TRUE ELSE FALSE END as is_tracked,
                        uj.status as tracking_status
                    FROM jobs j
                    LEFT JOIN user_jobs uj ON j.id = uj.job_id AND uj.user_id = ${user_param_idx}
                    WHERE j.company_id = $1 AND j.is_active = TRUE AND ({keyword_condition})
                    ORDER BY j.posted_date DESC NULLS LAST, j.created_at DESC
                    LIMIT ${param_idx}
                    """,
                    *params
                )
            else:
                params.append(limit)
                rows = await conn.fetch(
                    f"""
                    SELECT
                        j.*,
                        FALSE as is_tracked,
                        NULL as tracking_status
                    FROM jobs j
                    WHERE j.company_id = $1 AND j.is_active = TRUE AND ({keyword_condition})
                    ORDER BY j.posted_date DESC NULLS LAST, j.created_at DESC
                    LIMIT ${param_idx}
                    """,
                    *params
                )

            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to search jobs by title keywords")

    async def deactivate(self, job_id: str) -> Optional[Job]:
        """Mark job as inactive"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE jobs
                SET is_active = FALSE, deactivated_at = NOW()
                WHERE id = $1
                RETURNING *
                """,
                job_id
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to deactivate job")

    async def deactivate_missing_jobs(self, company_id: str, active_urls: List[str]) -> int:
        """Deactivate jobs that are no longer on company's career page"""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE jobs
                SET is_active = FALSE, deactivated_at = NOW()
                WHERE company_id = $1
                  AND is_active = TRUE
                  AND application_url != ALL($2)
                """,
                company_id,
                active_urls
            )
            # Extract count from result string like "UPDATE 5"
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to deactivate missing jobs")

    async def delete_by_company(self, company_id: str) -> int:
        """
        Delete all jobs for a specific company.

        Used when a company's career page returns jobs without unique URLs,
        requiring a full replacement strategy instead of upsert.

        Args:
            company_id: Company UUID

        Returns:
            Number of jobs deleted
        """
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM jobs WHERE company_id = $1",
                company_id
            )
            # Extract count from result string like "DELETE 15"
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to delete company jobs")

    async def bulk_insert(self, jobs_data: List[Dict[str, Any]]) -> List[Job]:
        """
        Bulk insert jobs without checking for conflicts.

        Used when doing a full replacement (delete + insert) for companies
        where jobs don't have unique application URLs.

        Args:
            jobs_data: List of job dicts with required fields

        Returns:
            List of inserted Job models
        """
        async def query(conn):
            rows = []
            for data in jobs_data:
                row = await conn.fetchrow(
                    """
                    INSERT INTO jobs (
                        company_id, title, location, role_type, seniority_level,
                        employment_type, remote_policy, salary_min, salary_max,
                        salary_currency, description, requirements, benefits,
                        raw_html_temp, markdown_temp, application_url, posted_date,
                        scraper_source, external_id, scraper_metadata, raw_data
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)
                    RETURNING *
                    """,
                    data["company_id"],
                    data["title"],
                    data.get("location"),
                    data.get("role_type"),
                    data.get("seniority_level"),
                    data.get("employment_type"),
                    data.get("remote_policy"),
                    data.get("salary_min"),
                    data.get("salary_max"),
                    data.get("salary_currency", "USD"),  # noqa: ignore principle linter - DB DEFAULT only applies when column omitted, not when NULL passed
                    data.get("description"),
                    data.get("requirements"),
                    data.get("benefits"),
                    data.get("raw_html_temp"),
                    data.get("markdown_temp"),
                    data["application_url"],
                    data.get("posted_date"),
                    data.get("scraper_source"),
                    data.get("external_id"),
                    dict_to_jsonb(data.get("scraper_metadata")),
                    dict_to_jsonb(data.get("raw_data"))
                )
                rows.append(row)

            return [Job(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to bulk insert jobs")

    # ============================================
    # USER-JOB TRACKING METHODS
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
    # JOB PIPELINE TRACKING METHODS (Pursuit Feature)
    # ============================================

    async def get_user_jobs_for_company(
        self, user_id: str, company_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all jobs a user is tracking for a specific company.

        Returns tracked jobs with full job details and pipeline fields.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            List of dicts with job details + tracking fields (status, priority, etc.)
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    j.*,
                    uj.status as tracking_status,
                    uj.priority,
                    uj.interview_date,
                    uj.offer_details,
                    uj.rejection_reason,
                    uj.notes,
                    uj.applied_at,
                    uj.created_at as tracked_at,
                    uj.updated_at as tracking_updated_at
                FROM user_jobs uj
                JOIN jobs j ON uj.job_id = j.id
                WHERE uj.user_id = $1 AND j.company_id = $2
                ORDER BY uj.created_at DESC
                """,
                user_id,
                company_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get user jobs for company")

    async def update_user_job_pipeline_fields(
        self, user_id: str, job_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update pipeline-specific fields on a tracked job.

        Supported fields: priority, interview_date, offer_details, rejection_reason, notes

        Args:
            user_id: User UUID
            job_id: Job UUID
            updates: Dict of fields to update

        Returns:
            Updated user_job record or None if not found
        """
        allowed_fields = {"priority", "interview_date", "offer_details", "rejection_reason", "notes"}

        async def query(conn):
            update_fields = []
            values = [user_id, job_id]
            param_num = 3

            for field, value in updates.items():
                if field not in allowed_fields:
                    continue

                # Handle JSONB field
                if field == "offer_details":
                    value = dict_to_jsonb(value) if value else None

                update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                # No valid fields to update, return current record
                row = await conn.fetchrow(
                    "SELECT * FROM user_jobs WHERE user_id = $1 AND job_id = $2",
                    user_id,
                    job_id,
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

        return await self._execute_query(query, "Failed to update job pipeline fields")

    async def update_job_interview_date(
        self, user_id: str, job_id: str, interview_date: Optional[datetime]
    ) -> Optional[Dict[str, Any]]:
        """Set or clear the scheduled interview date for a tracked job."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_jobs
                SET interview_date = $3, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
                interview_date,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update interview date")

    async def update_job_offer_details(
        self, user_id: str, job_id: str, offer_details: Optional[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Store offer details (salary, equity, start_date, etc) as JSONB."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_jobs
                SET offer_details = $3, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
                dict_to_jsonb(offer_details) if offer_details else None,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update offer details")

    async def update_job_rejection_reason(
        self, user_id: str, job_id: str, rejection_reason: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """Record why user was rejected or withdrew from a job."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_jobs
                SET rejection_reason = $3, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
                rejection_reason,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update rejection reason")

    async def update_job_priority(
        self, user_id: str, job_id: str, priority: str
    ) -> Optional[Dict[str, Any]]:
        """Set job priority level (low/medium/high) for pipeline sorting."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_jobs
                SET priority = $3, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
                priority,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update job priority")

    async def get_jobs_with_upcoming_interviews(
        self, user_id: str, days_ahead: int = 7
    ) -> List[Dict[str, Any]]:
        """Get tracked jobs with interviews scheduled within N days."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT uj.*, j.title, j.company_id, c.name as company_name
                FROM user_jobs uj
                JOIN jobs j ON uj.job_id = j.id
                JOIN companies c ON j.company_id = c.id
                WHERE uj.user_id = $1
                  AND uj.interview_date IS NOT NULL
                  AND uj.interview_date >= NOW()
                  AND uj.interview_date <= NOW() + INTERVAL '1 day' * $2
                ORDER BY uj.interview_date ASC
                """,
                user_id,
                days_ahead,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get upcoming interviews")

    # ============================================
    # JOB ENRICHMENT METHODS
    # ============================================

    async def start_enrichment(self, job_id: str, user_id: str) -> bool:
        """
        Atomically start job enrichment if not already in progress.

        Uses atomic UPDATE with WHERE clause to prevent race conditions.
        Only succeeds if enrichment_status is NULL or 'failed'.

        Also handles stale enrichments: if enrichment_started_at > 5 min ago
        and status is still 'in_progress', we consider it stale and reset.

        Args:
            job_id: Job UUID
            user_id: User who triggered enrichment (for LLM quota tracking)

        Returns:
            True if successfully started (or was stale and reset)
            False if enrichment already in progress

        Note: Does not raise on race condition - returns False instead.
        """
        async def query(conn):
            # Try to atomically claim the job for enrichment
            # Allow starting if:
            # 1. enrichment_status is NULL (never started)
            # 2. enrichment_status is 'failed' (retry after failure)
            # 3. enrichment_status is 'in_progress' but started > 5 min ago (stale)
            result = await conn.execute(
                """
                UPDATE jobs
                SET enrichment_status = 'in_progress',
                    enrichment_started_at = NOW(),
                    enrichment_requested_by = $2,
                    enrichment_error = NULL,
                    updated_at = NOW()
                WHERE id = $1
                  AND (
                      enrichment_status IS NULL
                      OR enrichment_status = 'failed'
                      OR (
                          enrichment_status = 'in_progress'
                          AND enrichment_started_at < NOW() - INTERVAL '5 minutes'
                      )
                  )
                """,
                job_id,
                user_id
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to start job enrichment")

    async def complete_enrichment(
        self,
        job_id: str,
        job_details: Dict[str, Any]
    ) -> Optional[Job]:
        """
        Mark job enrichment as completed with extracted details.

        Args:
            job_id: Job UUID
            job_details: Extracted job details dict

        Returns:
            Updated Job model or None if job not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE jobs
                SET job_details = $2,
                    job_details_scraped_at = NOW(),
                    enrichment_status = 'completed',
                    enrichment_error = NULL,
                    updated_at = NOW()
                WHERE id = $1
                RETURNING *
                """,
                job_id,
                dict_to_jsonb(job_details)
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to complete job enrichment")

    async def fail_enrichment(self, job_id: str, error: str) -> Optional[Job]:
        """
        Mark job enrichment as failed with error message.

        Args:
            job_id: Job UUID
            error: Error message describing the failure

        Returns:
            Updated Job model or None if job not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE jobs
                SET enrichment_status = 'failed',
                    enrichment_error = $2,
                    updated_at = NOW()
                WHERE id = $1
                RETURNING *
                """,
                job_id,
                error
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark job enrichment as failed")

    async def get_enrichment_requested_by(self, job_id: str) -> Optional[str]:
        """
        Get the user_id of who requested enrichment for a job.

        Used by webhook handler to look up the user for LLM quota tracking
        when the scraper service returns results.

        Args:
            job_id: Job UUID

        Returns:
            User ID string or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT enrichment_requested_by
                FROM jobs
                WHERE id = $1
                """,
                job_id
            )
            if row and row['enrichment_requested_by']:
                return str(row['enrichment_requested_by'])
            return None

        return await self._execute_query(query, "Failed to get enrichment_requested_by")


# Global singleton instance
jobs_dao = JobsDAO()
