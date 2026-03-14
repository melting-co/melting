"""
Job Tracking DAO - manages user's job tracking and activities.

V2 Design:
- job_tracking: user's relationship with jobs (status, notes, offer)
- job_activities: timeline events for job applications

Tables accessed:
- job_tracking (user's relationship with jobs)
- job_activities (job application timeline events)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import JobActivity, JobTracking
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict

# Valid job tracking statuses
JOB_STATUSES = {"saved", "applied", "interviewing", "offer", "rejected", "withdrawn"}


class JobTrackingDAO(BaseDAO):
    """Data access for user job tracking and activities."""

    # =========================================================================
    # JOB TRACKING
    # =========================================================================

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        status: str = "saved",
        notes: Optional[str] = None,
    ) -> JobTracking:
        """
        Add job to user's tracking or update if already tracked.

        Uses upsert to handle race conditions.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO job_tracking (user_id, job_id, status, notes)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id, job_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = COALESCE(EXCLUDED.notes, job_tracking.notes),
                    updated_at = NOW()
                RETURNING *
                """,
                user_id,
                job_id,
                status,
                notes,
            )
            return JobTracking(**dict(row))

        return await self._execute_query(query, "Failed to track job")

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """
        Remove job from user's tracking.

        Returns:
            True if job was untracked, False if not found
        """

        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM job_tracking
                WHERE user_id = $1 AND job_id = $2
                """,
                user_id,
                job_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack job")

    async def update_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        applied_at: Optional[datetime] = None,
        interview_date: Optional[datetime] = None,
        clear_interview_date: bool = False,
        offer: Optional[Dict[str, Any]] = None,
    ) -> Optional[JobTracking]:
        """Update job tracking fields."""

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

            if interview_date is not None:
                update_fields.append(f"interview_date = ${param_num}")
                values.append(interview_date)
                param_num += 1
            elif clear_interview_date:
                update_fields.append("interview_date = NULL")

            if offer is not None:
                update_fields.append(f"offer = ${param_num}::jsonb")
                values.append(dict_to_jsonb(offer))
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    """
                    SELECT * FROM job_tracking
                    WHERE user_id = $1 AND job_id = $2
                    """,
                    user_id,
                    job_id,
                )
                return JobTracking(**dict(row)) if row else None

            query_str = f"""
                UPDATE job_tracking
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
            """  # noqa: SQL-safe - field names hardcoded above

            row = await conn.fetchrow(query_str, *values)
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update job tracking")

    async def get_tracked_job(
        self,
        user_id: str,
        job_id: str,
    ) -> Optional[JobTracking]:
        """Get tracking record for a single job."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM job_tracking
                WHERE user_id = $1 AND job_id = $2
                """,
                user_id,
                job_id,
            )
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job tracking")

    async def is_tracking_job(self, user_id: str, job_id: str) -> bool:
        """Check if user is tracking a job."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT 1 FROM job_tracking
                WHERE user_id = $1 AND job_id = $2
                """,
                user_id,
                job_id,
            )
            return row is not None

        return await self._execute_query(query, "Failed to check job tracking")

    async def get_tracked_jobs(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked jobs with full job and company details.

        Returns dicts with tracking fields + job fields + company name.
        """

        async def query(conn):
            conditions = ["jt.user_id = $1"]
            params = [user_id]
            param_idx = 2

            if company_id:
                conditions.append(f"j.company_id = ${param_idx}")
                params.append(company_id)
                param_idx += 1

            if status:
                conditions.append(f"jt.status = ${param_idx}")
                params.append(status)
                param_idx += 1

            params.extend([limit, offset])

            rows = await conn.fetch(
                f"""
                SELECT
                    jt.user_id,
                    jt.job_id,
                    jt.status,
                    jt.applied_at,
                    jt.interview_date,
                    jt.notes,
                    jt.offer,
                    jt.form_url,
                    jt.application_state,
                    jt.application_submitted_at,
                    jt.application_error,
                    jt.created_at,
                    jt.updated_at,
                    j.title,
                    j.location,
                    j.department,
                    j.seniority,
                    j.remote_policy,
                    j.salary_min,
                    j.salary_max,
                    j.application_url,
                    j.company_id,
                    j.enrichment,
                    j.enrichment_status,
                    j.enriched_at,
                    c.name as company_name,
                    c.logo_url as company_logo_url
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE {' AND '.join(conditions)}
                ORDER BY jt.updated_at DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,  # noqa: SQL-safe - conditions built from hardcoded strings
                *params,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked jobs")

    async def get_tracked_jobs_count_by_status(self, user_id: str) -> Dict[str, int]:
        """Get counts grouped by status."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM job_tracking
                WHERE user_id = $1
                GROUP BY status
                """,
                user_id,
            )
            return {row["status"]: row["count"] for row in rows}

        return await self._execute_query(query, "Failed to get job tracking counts")

    async def get_jobs_by_company(
        self,
        user_id: str,
        company_id: str,
    ) -> List[Dict[str, Any]]:
        """Get all tracked jobs for a specific company."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.*,
                    j.title,
                    j.location,
                    j.application_url,
                    j.enrichment,
                    j.enrichment_status,
                    j.enriched_at
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                WHERE jt.user_id = $1 AND j.company_id = $2
                ORDER BY jt.updated_at DESC
                """,
                user_id,
                company_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get jobs by company")

    async def get_upcoming_interviews(
        self,
        user_id: str,
        days_ahead: int = 7,
    ) -> List[Dict[str, Any]]:
        """Get jobs with interviews scheduled in the next N days."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.*,
                    j.title,
                    j.company_id,
                    c.name as company_name
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1
                  AND jt.interview_date >= NOW()
                  AND jt.interview_date <= NOW() + ($2 || ' days')::interval
                ORDER BY jt.interview_date ASC
                """,
                user_id,
                str(days_ahead),
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get upcoming interviews")

    async def get_saved_jobs_to_apply(
        self,
        user_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get saved jobs that haven't been applied to yet."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.job_id,
                    jt.created_at,
                    j.title,
                    j.application_url,
                    j.company_id,
                    c.name as company_name
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1
                  AND jt.status = 'saved'
                  AND jt.application_state IS NULL
                ORDER BY jt.created_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get saved jobs to apply")

    # =========================================================================
    # APPLICATION AUTOMATION
    # =========================================================================

    async def update_application_state(
        self,
        job_id: str,
        user_id: str,
        state: Optional[str],
        error: Optional[str] = None,
        form_url: Optional[str] = None,
    ) -> Optional[JobTracking]:
        """
        Update application state for a tracked job.

        State transitions:
        - null → 'draft': fill_and_save() called
        - 'draft' → 'submitted': Extension reports success
        - 'draft' → 'failed': Extension reports failure
        - 'failed' → 'draft': Retry with fill_and_save()

        Args:
            job_id: Job UUID
            user_id: User UUID
            state: New application state ('draft', 'submitted', 'failed', or None)
            error: Error message if state is 'failed'
            form_url: Actual form URL discovered by extension (optional)

        Returns:
            Updated JobTracking or None if not found
        """

        async def query(conn):
            update_fields = ["application_state = $3"]
            values = [user_id, job_id, state]
            param_num = 4

            if state == "submitted":
                update_fields.append("application_submitted_at = NOW()")
                update_fields.append("application_error = NULL")
            elif state == "failed":
                update_fields.append(f"application_error = ${param_num}")
                values.append(error)
                param_num += 1
            elif state == "draft":
                update_fields.append("application_error = NULL")

            if form_url is not None:
                update_fields.append(f"form_url = ${param_num}")
                values.append(form_url)
                param_num += 1

            query_str = f"""
                UPDATE job_tracking
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update application state")

    async def save_application_draft(
        self,
        job_id: str,
        user_id: str,
        draft_data: Dict[str, Any],
        form_url: Optional[str] = None,
    ) -> Optional[JobTracking]:
        """
        Save application draft data for a tracked job.

        Sets application_state to 'draft' if not already set.

        Args:
            job_id: Job UUID
            user_id: User UUID
            draft_data: ApplicationDraft as dict (fill_values, form_structure, timestamps)
            form_url: Actual form URL discovered by extension (optional)

        Returns:
            Updated JobTracking or None if not found
        """

        async def query(conn):
            update_fields = [
                "application_draft = $3::jsonb",
                "application_state = COALESCE(application_state, 'draft')",
            ]
            values = [user_id, job_id, dict_to_jsonb(draft_data)]
            param_num = 4

            if form_url is not None:
                update_fields.append(f"form_url = ${param_num}")
                values.append(form_url)
                param_num += 1

            query_str = f"""
                UPDATE job_tracking
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to save application draft")

    async def get_application_draft(
        self,
        job_id: str,
        user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get application draft for a tracked job.

        Returns:
            Draft data dict or None if not found or no draft
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT application_draft FROM job_tracking
                WHERE user_id = $1 AND job_id = $2
                """,
                user_id,
                job_id,
            )
            if row and row["application_draft"]:
                return row_to_dict({"draft": row["application_draft"]})["draft"]
            return None

        return await self._execute_query(query, "Failed to get application draft")

    async def get_jobs_by_application_state(
        self,
        user_id: str,
        state: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked jobs filtered by application state.

        Used by get_pending_applications MCP tool to find jobs in 'draft' state.

        Returns:
            List of dicts with tracking + job + company details
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.user_id,
                    jt.job_id,
                    jt.status,
                    jt.applied_at,
                    jt.notes,
                    jt.form_url,
                    jt.application_state,
                    jt.application_submitted_at,
                    jt.application_draft,
                    jt.application_error,
                    jt.created_at,
                    jt.updated_at,
                    j.title,
                    j.location,
                    j.application_url,
                    j.company_id,
                    c.name as company_name,
                    c.logo_url as company_logo_url
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1 AND jt.application_state = $2
                ORDER BY jt.updated_at DESC
                LIMIT $3 OFFSET $4
                """,
                user_id,
                state,
                limit,
                offset,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get jobs by application state")

    async def get_draft_by_form_url(
        self,
        user_id: str,
        form_url: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Find a draft by the form URL.

        Used by extension to check if there's a saved draft for the current page.
        Matches on form_url column (set during extract_form when navigation occurs).
        Also checks application_url from jobs table as fallback.

        Returns:
            Dict with job_id, draft data, and metadata if found
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    jt.job_id,
                    jt.application_draft,
                    jt.application_state,
                    jt.form_url,
                    j.application_url,
                    j.title as job_title,
                    c.name as company_name
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1
                  AND jt.application_state = 'draft'
                  AND jt.application_draft IS NOT NULL
                  AND (jt.form_url = $2 OR j.application_url = $2)
                LIMIT 1
                """,
                user_id,
                form_url,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to get draft by form URL")

    async def mark_application_submitted(
        self,
        job_id: str,
        user_id: str,
    ) -> Optional[JobTracking]:
        """
        Mark application as successfully submitted.

        Sets:
        - application_state = 'submitted'
        - status = 'applied'
        - application_submitted_at = NOW()
        - applied_at = NOW()
        - application_error = NULL (clear any previous error)

        Args:
            job_id: Job UUID
            user_id: User UUID

        Returns:
            Updated JobTracking or None if not found
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE job_tracking
                SET application_state = 'submitted',
                    status = 'applied',
                    application_submitted_at = NOW(),
                    applied_at = NOW(),
                    application_error = NULL,
                    updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
            )
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark application submitted")

    async def mark_application_failed(
        self,
        job_id: str,
        user_id: str,
        error: str,
    ) -> Optional[JobTracking]:
        """
        Mark application submission as failed.

        Sets:
        - application_state = 'failed'
        - application_error = error message

        Preserves the application_draft so user can retry.

        Args:
            job_id: Job UUID
            user_id: User UUID
            error: Error message from extension

        Returns:
            Updated JobTracking or None if not found
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE job_tracking
                SET application_state = 'failed',
                    application_error = $3,
                    updated_at = NOW()
                WHERE user_id = $1 AND job_id = $2
                RETURNING *
                """,
                user_id,
                job_id,
                error,
            )
            return JobTracking(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to mark application failed")

    async def get_jobs_with_cover_letters(
        self,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked jobs that have a cover letter in the application draft.

        Returns dicts with job_id, job title, company name, cover letter metadata,
        and total_count (total matching rows before LIMIT/OFFSET).
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.job_id,
                    jt.application_draft->'documents'->'cover_letter'->>'text' as cover_letter_text,
                    jt.application_draft->'documents'->'cover_letter'->>'generated_at' as generated_at,
                    jt.status,
                    jt.application_state,
                    j.title as job_title,
                    j.company_id,
                    c.name as company_name,
                    c.logo_url as company_logo_url,
                    COUNT(*) OVER() as total_count
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1
                  AND jt.application_draft->'documents'->'cover_letter'->>'text' IS NOT NULL
                ORDER BY NULLIF(jt.application_draft->'documents'->'cover_letter'->>'generated_at', '')::timestamptz DESC NULLS LAST
                LIMIT $2
                OFFSET $3
                """,
                user_id,
                limit,
                offset,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get jobs with cover letters")

    async def get_jobs_with_tailored_resumes(
        self,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Get tracked jobs that have a tailored resume in the application draft.

        Returns dicts with job_id, job title, company name, resume metadata,
        and total_count (total matching rows before LIMIT/OFFSET).
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    jt.job_id,
                    jt.application_draft->'documents'->'resume'->'sections' as resume_sections,
                    jt.application_draft->'documents'->'resume'->'style' as resume_style,
                    jt.application_draft->'documents'->'resume'->>'generated_at' as generated_at,
                    jt.status,
                    jt.application_state,
                    j.title as job_title,
                    j.company_id,
                    c.name as company_name,
                    c.logo_url as company_logo_url,
                    COUNT(*) OVER() as total_count
                FROM job_tracking jt
                JOIN jobs j ON j.id = jt.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE jt.user_id = $1
                  AND jt.application_draft->'documents'->'resume'->'sections' IS NOT NULL
                ORDER BY NULLIF(jt.application_draft->'documents'->'resume'->>'generated_at', '')::timestamptz DESC NULLS LAST
                LIMIT $2
                OFFSET $3
                """,
                user_id,
                limit,
                offset,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get jobs with tailored resumes")

    # =========================================================================
    # JOB ACTIVITIES
    # =========================================================================

    async def create_activity(
        self,
        user_id: str,
        job_id: str,
        activity_type: str,
        title: str,
        notes: Optional[str] = None,
        occurred_at: Optional[datetime] = None,
        contact_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> JobActivity:
        """Create job activity event."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO job_activities (
                    user_id, job_id, contact_id, activity_type,
                    title, notes, metadata, occurred_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, COALESCE($8, NOW()))
                RETURNING *
                """,
                user_id,
                job_id,
                contact_id,
                activity_type,
                title,
                notes,
                dict_to_jsonb(metadata),
                occurred_at,
            )
            return JobActivity(**dict(row))

        return await self._execute_query(query, "Failed to create job activity")

    async def get_activities(
        self,
        user_id: str,
        job_id: str,
        limit: int = 50,
    ) -> List[JobActivity]:
        """Get activity timeline for a job."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM job_activities
                WHERE user_id = $1 AND job_id = $2
                ORDER BY occurred_at DESC
                LIMIT $3
                """,
                user_id,
                job_id,
                limit,
            )
            return [JobActivity(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch job activities")

    async def get_activities_for_company(
        self,
        user_id: str,
        company_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get all job activities across all jobs at a company."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ja.*,
                    j.title as job_title
                FROM job_activities ja
                JOIN jobs j ON j.id = ja.job_id
                WHERE ja.user_id = $1 AND j.company_id = $2
                ORDER BY ja.occurred_at DESC
                LIMIT $3
                """,
                user_id,
                company_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch company job activities")

    async def get_recent_activities(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get recent activities across all jobs."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ja.*,
                    j.title as job_title,
                    c.name as company_name
                FROM job_activities ja
                JOIN jobs j ON j.id = ja.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE ja.user_id = $1
                ORDER BY ja.occurred_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch recent job activities")

    async def get_activities_by_type(
        self,
        user_id: str,
        activity_type: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get activities of a specific type across all jobs."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    ja.*,
                    j.title as job_title,
                    c.name as company_name
                FROM job_activities ja
                JOIN jobs j ON j.id = ja.job_id
                JOIN companies c ON c.id = j.company_id
                WHERE ja.user_id = $1 AND ja.activity_type = $2
                ORDER BY ja.occurred_at DESC
                LIMIT $3
                """,
                user_id,
                activity_type,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch activities by type")


job_tracking_dao = JobTrackingDAO()
