"""
Signals DAO - manages funding/hiring signals from scrapers.

Tables accessed:
- signals
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import dict_to_jsonb


class SignalsDAO(BaseDAO):
    """Data access for signals table."""

    async def insert_signal(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Insert a new signal, skipping duplicates (same company + type + date).

        Returns:
            Dict with signal data if inserted, None if duplicate
        """

        async def query(conn):
            # Parse signal_date if it's a string
            signal_date = data.get("signal_date")
            if signal_date and isinstance(signal_date, str):
                try:
                    signal_date = datetime.strptime(signal_date[:10], "%Y-%m-%d").date()
                except ValueError:
                    signal_date = None

            row = await conn.fetchrow(
                """
                INSERT INTO signals (
                    company_name, company_domain, category, signal_type,
                    source, source_url, title, signal_date, data
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
                ON CONFLICT (LOWER(company_name), signal_type, signal_date) DO NOTHING
                RETURNING *
                """,
                data["company_name"],
                data.get("company_domain"),
                data["category"],
                data["signal_type"],
                data["source"],
                data["source_url"],
                data["title"],
                signal_date,
                dict_to_jsonb(data.get("data")),
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to insert signal")

    async def insert_resolved_signal(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Insert a signal with company_id and processed_at in a single INSERT.

        Use when company_id is already known (skips separate mark_processed call).

        Returns:
            Dict with signal data if inserted, None if duplicate
        """

        async def query(conn):
            signal_date = data.get("signal_date")
            if signal_date and isinstance(signal_date, str):
                try:
                    signal_date = datetime.strptime(signal_date[:10], "%Y-%m-%d").date()
                except ValueError:
                    signal_date = None

            row = await conn.fetchrow(
                """
                INSERT INTO signals (
                    company_name, company_domain, category, signal_type,
                    source, source_url, title, signal_date, data,
                    company_id, processed_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, NOW())
                ON CONFLICT (LOWER(company_name), signal_type, signal_date) DO NOTHING
                RETURNING *
                """,
                data["company_name"],
                data.get("company_domain"),
                data["category"],
                data["signal_type"],
                data["source"],
                data["source_url"],
                data["title"],
                signal_date,
                dict_to_jsonb(data.get("data")),
                data["company_id"],
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to insert resolved signal")

    async def bulk_insert_signals(
        self, signals: List[Dict[str, Any]]
    ) -> Dict[str, int]:
        """
        Bulk insert signals, skipping duplicates.

        If company_id is provided, signal is marked as processed immediately.
        """

        async def transaction(conn):
            inserted = 0
            duplicates_skipped = 0

            for data in signals:
                signal_date = data.get("signal_date")
                if signal_date and isinstance(signal_date, str):
                    try:
                        signal_date = datetime.strptime(signal_date[:10], "%Y-%m-%d").date()
                    except ValueError:
                        signal_date = None

                company_id = data.get("company_id")

                row = await conn.fetchrow(
                    """
                    INSERT INTO signals (
                        company_name, company_domain, category, signal_type,
                        source, source_url, title, signal_date, data,
                        company_id, processed_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10::uuid,
                            CASE WHEN $10 IS NOT NULL THEN NOW() ELSE NULL END)
                    ON CONFLICT (LOWER(company_name), signal_type, signal_date) DO NOTHING
                    RETURNING id
                    """,
                    data["company_name"],
                    data.get("company_domain"),
                    data["category"],
                    data["signal_type"],
                    data["source"],
                    data["source_url"],
                    data["title"],
                    signal_date,
                    dict_to_jsonb(data.get("data")),
                    company_id,
                )

                if row:
                    inserted += 1
                else:
                    duplicates_skipped += 1

            return {"inserted": inserted, "duplicates_skipped": duplicates_skipped}

        return await self._execute_in_transaction(
            transaction, "Failed to bulk insert signals"
        )

    async def get_unprocessed_signals(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get unprocessed signals (where processed_at is NULL).

        Returns:
            List of signal dicts ordered by created_at
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM signals
                WHERE processed_at IS NULL
                ORDER BY created_at ASC
                LIMIT $1
                """,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch unprocessed signals")

    async def mark_processed(
        self,
        signal_id: str,
        company_id: Optional[str] = None,
    ) -> None:
        """Mark a signal as processed and optionally link it to a company."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE signals
                SET processed_at = NOW(),
                    company_id = $2
                WHERE id = $1
                """,
                signal_id,
                company_id,
            )

        await self._execute_query(query, "Failed to mark signal as processed")

    async def get_signals_for_company(
        self,
        company_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get signals linked to a company.

        Returns:
            List of signal dicts ordered by signal_date DESC
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM signals
                WHERE company_id = $1
                ORDER BY signal_date DESC NULLS LAST, created_at DESC
                LIMIT $2
                """,
                company_id,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to fetch signals for company"
        )

    async def get_by_id(self, signal_id: str) -> Optional[Dict[str, Any]]:
        """Get signal by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM signals WHERE id = $1",
                signal_id,
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch signal")

    async def get_recent_signals(
        self,
        days: int = 14,
        limit: int = 50,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent signals for the frontend.

        Returns:
            List of signal dicts with isTracked field if user_id provided
        """

        async def query(conn):
            if user_id:
                # Join with company_tracking to get tracking status
                # Join with companies to get logo_url
                rows = await conn.fetch(
                    """
                    SELECT
                        s.*,
                        c.logo_url,
                        ct.user_id IS NOT NULL as is_tracked
                    FROM signals s
                    LEFT JOIN companies c ON s.company_id = c.id
                    LEFT JOIN company_tracking ct
                        ON s.company_id = ct.company_id
                        AND ct.user_id = $3
                    WHERE s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT $2
                    """,
                    days,
                    limit,
                    user_id,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT s.*, c.logo_url, FALSE as is_tracked
                    FROM signals s
                    LEFT JOIN companies c ON s.company_id = c.id
                    WHERE s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT $2
                    """,
                    days,
                    limit,
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch recent signals")

    async def get_filtered_signals(
        self,
        days: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
        category: Optional[str] = None,
        signal_type: Optional[str] = None,
        source: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent signals with optional filtering and pagination.

        When days is None, no date filter is applied (returns all signals).

        Returns:
            List of signal dicts with isTracked field if user_id provided
        """

        async def query(conn):
            where_clauses: List[str] = []
            params: List[Any] = []
            param_idx = 1

            if days is not None:
                where_clauses.append(f"s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * ${param_idx}")
                params.append(days)
                param_idx += 1

            if category:
                where_clauses.append(f"s.category = ${param_idx}")
                params.append(category)
                param_idx += 1

            if signal_type:
                where_clauses.append(f"s.signal_type = ${param_idx}")
                params.append(signal_type)
                param_idx += 1

            if source:
                if source.lower() in ("builtin", "startups_gallery"):
                    where_clauses.append(f"LOWER(s.source) LIKE ${param_idx}")
                    params.append(f"{source.lower()}%")
                else:
                    where_clauses.append(f"LOWER(s.source) = LOWER(${param_idx})")
                    params.append(source)
                param_idx += 1

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

            # user_id param comes before limit/offset
            if user_id:
                params.append(user_id)
                user_param = f"${param_idx}"
                param_idx += 1

            # limit and offset are always at the end
            limit_param = f"${param_idx}"
            offset_param = f"${param_idx + 1}"
            params.extend([limit, offset])

            if user_id:
                rows = await conn.fetch(
                    f"""
                    SELECT
                        s.*,
                        c.logo_url,
                        ct.user_id IS NOT NULL as is_tracked
                    FROM signals s
                    LEFT JOIN companies c ON s.company_id = c.id
                    LEFT JOIN company_tracking ct
                        ON s.company_id = ct.company_id
                        AND ct.user_id = {user_param}
                    WHERE {where_sql}
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT {limit_param} OFFSET {offset_param}
                    """,
                    *params,
                )
            else:
                rows = await conn.fetch(
                    f"""
                    SELECT s.*, c.logo_url, FALSE as is_tracked
                    FROM signals s
                    LEFT JOIN companies c ON s.company_id = c.id
                    WHERE {where_sql}
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT {limit_param} OFFSET {offset_param}
                    """,
                    *params,
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch filtered signals")

    async def get_filtered_signals_count(
        self,
        days: Optional[int] = None,
        category: Optional[str] = None,
        signal_type: Optional[str] = None,
        source: Optional[str] = None,
    ) -> int:
        """
        Get count of signals matching filters (for pagination).

        When days is None, no date filter is applied.

        Returns:
            Total count of matching signals
        """

        async def query(conn):
            where_clauses: List[str] = []
            params: List[Any] = []
            param_idx = 1

            if days is not None:
                where_clauses.append(f"s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * ${param_idx}")
                params.append(days)
                param_idx += 1

            if category:
                where_clauses.append(f"s.category = ${param_idx}")
                params.append(category)
                param_idx += 1

            if signal_type:
                where_clauses.append(f"s.signal_type = ${param_idx}")
                params.append(signal_type)
                param_idx += 1

            if source:
                if source.lower() in ("builtin", "startups_gallery"):
                    where_clauses.append(f"LOWER(s.source) LIKE ${param_idx}")
                    params.append(f"{source.lower()}%")
                else:
                    where_clauses.append(f"LOWER(s.source) = LOWER(${param_idx})")
                    params.append(source)
                param_idx += 1

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

            count = await conn.fetchval(
                f"""
                SELECT COUNT(*)
                FROM signals s
                WHERE {where_sql}
                """,
                *params,
            )
            return count

        return await self._execute_query(query, "Failed to count filtered signals")

    async def get_market_intelligence(
        self,
        days: int = 14,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Get signals that are not linked to any company (general market intelligence).

        Returns:
            List of signal dicts for unlinked signals
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT *
                FROM signals
                WHERE company_id IS NULL
                  AND signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1
                ORDER BY signal_date DESC NULLS LAST, created_at DESC
                LIMIT $2
                """,
                days,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch market intelligence")

    async def get_hot_companies(
        self,
        days: int = 14,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        Get companies ranked by recent signal activity.

        Returns:
            List of dicts with company info and signal counts
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    c.id as company_id,
                    c.name as company_name,
                    c.domain as company_domain,
                    c.industry,
                    COUNT(s.id) as signal_count,
                    COUNT(CASE WHEN s.signal_type = 'funding' THEN 1 END) as funding_count,
                    COUNT(CASE WHEN s.signal_type = 'hiring' THEN 1 END) as hiring_count,
                    COUNT(CASE WHEN s.signal_type = 'news' THEN 1 END) as news_count,
                    MAX(s.signal_date) as latest_signal_date
                FROM signals s
                INNER JOIN companies c ON s.company_id = c.id
                WHERE s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1
                  AND s.company_id IS NOT NULL
                GROUP BY c.id, c.name, c.domain, c.industry
                ORDER BY signal_count DESC, latest_signal_date DESC
                LIMIT $2
                """,
                days,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch hot companies")

    async def get_stats(self) -> Dict[str, Any]:
        """
        Get signal statistics.

        Returns:
            Dict with counts by source, category, and processing status
        """

        async def query(conn):
            # Total counts
            total = await conn.fetchval("SELECT COUNT(*) FROM signals")
            processed = await conn.fetchval(
                "SELECT COUNT(*) FROM signals WHERE processed_at IS NOT NULL"
            )
            linked = await conn.fetchval(
                "SELECT COUNT(*) FROM signals WHERE company_id IS NOT NULL"
            )

            # By source
            source_rows = await conn.fetch(
                """
                SELECT source, COUNT(*) as count
                FROM signals
                GROUP BY source
                ORDER BY count DESC
                """
            )
            by_source = {row["source"]: row["count"] for row in source_rows}

            # By category
            category_rows = await conn.fetch(
                """
                SELECT category, COUNT(*) as count
                FROM signals
                GROUP BY category
                ORDER BY count DESC
                """
            )
            by_category = {row["category"]: row["count"] for row in category_rows}

            return {
                "total": total,
                "processed": processed,
                "unprocessed": total - processed,
                "linked_to_company": linked,
                "unlinked": processed - linked,
                "by_source": by_source,
                "by_category": by_category,
            }

        return await self._execute_query(query, "Failed to get signal stats")

    async def get_source_stats(
        self,
        days: int = 30,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get signal counts grouped by source.

        Returns:
            List of dicts with source, total, new_count (today), match_count (tracked)
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT s.source, COUNT(*) as total,
                  COUNT(CASE WHEN s.signal_date >= CURRENT_DATE THEN 1 END) as new_count,
                  COUNT(CASE WHEN ct.user_id IS NOT NULL THEN 1 END) as match_count
                FROM signals s
                LEFT JOIN company_tracking ct ON s.company_id = ct.company_id AND ct.user_id = $2
                WHERE s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1
                  AND s.source IS NOT NULL
                GROUP BY s.source ORDER BY total DESC
                """,
                days,
                user_id,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get source stats")

    async def get_daily_activity(
        self,
        user_id: str,
        days: int = 7,
    ) -> List[Dict[str, Any]]:
        """
        Get daily activity counts across job applications, emails, tasks, and contacts.

        Returns:
            List of dicts with activity_date, action_type, count
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT activity_date, action_type, COUNT(*)::int as count
                FROM (
                    SELECT applied_at::date AS activity_date, 'application' AS action_type
                    FROM job_tracking
                    WHERE user_id = $1
                      AND applied_at IS NOT NULL
                      AND applied_at >= CURRENT_DATE - INTERVAL '1 day' * $2

                    UNION ALL

                    SELECT sent_at::date AS activity_date, 'email' AS action_type
                    FROM outreach_messages
                    WHERE user_id = $1
                      AND direction = 'outbound'
                      AND sent_at IS NOT NULL
                      AND sent_at >= CURRENT_DATE - INTERVAL '1 day' * $2

                    UNION ALL

                    SELECT completed_at::date AS activity_date, 'task' AS action_type
                    FROM user_tasks
                    WHERE user_id = $1
                      AND status = 'completed'
                      AND completed_at IS NOT NULL
                      AND completed_at >= CURRENT_DATE - INTERVAL '1 day' * $2

                    UNION ALL

                    SELECT created_at::date AS activity_date, 'contact' AS action_type
                    FROM contact_tracking
                    WHERE user_id = $1
                      AND created_at >= CURRENT_DATE - INTERVAL '1 day' * $2
                ) activity
                GROUP BY activity_date, action_type
                ORDER BY activity_date
                """,
                user_id,
                days,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch daily activity")

    # SCRAPER RUN TRACKING

    async def create_scraper_run(
        self,
        run_id: str,
        source: str,
        run_type: str = "manual",
        client_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new scraper run record.

        Args:
            run_id: UUID for the run (generated by client)
            source: Signal source (techcrunch, builtin_nyc, etc.)
            run_type: Type of run (manual, scheduled)
            client_metadata: Optional metadata from the client

        Returns:
            Dict with the created run record
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO scraper_runs (id, source, run_type, client_metadata)
                VALUES ($1, $2, $3, $4::jsonb)
                ON CONFLICT (id) DO NOTHING
                RETURNING *
                """,
                run_id,
                source,
                run_type,
                dict_to_jsonb(client_metadata),
            )
            # If conflict, fetch the existing row
            if row is None:
                row = await conn.fetchrow(
                    "SELECT * FROM scraper_runs WHERE id = $1",
                    run_id,
                )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to create scraper run")

    async def update_scraper_run_upload_results(
        self,
        run_id: str,
        signals_scraped: int,
        signals_uploaded: int,
        duplicates_skipped: int,
    ) -> None:
        """Update run with upload results."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_runs
                SET signals_scraped = COALESCE(signals_scraped, 0) + $2,
                    signals_uploaded = COALESCE(signals_uploaded, 0) + $3,
                    duplicates_skipped = COALESCE(duplicates_skipped, 0) + $4
                WHERE id = $1
                """,
                run_id,
                signals_scraped,
                signals_uploaded,
                duplicates_skipped,
            )

        await self._execute_query(query, "Failed to update scraper run upload results")

    async def update_scraper_run_process_results(
        self,
        run_id: str,
        processed: int,
        linked: int,
        unlinked: int,
    ) -> None:
        """Update run with processing results."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_runs
                SET signals_processed = $2,
                    signals_linked = $3,
                    signals_unlinked = $4
                WHERE id = $1
                """,
                run_id,
                processed,
                linked,
                unlinked,
            )

        await self._execute_query(query, "Failed to update scraper run process results")

    async def mark_scraper_run_completed(self, run_id: str) -> None:
        """Mark run as completed."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_runs
                SET status = 'completed',
                    completed_at = NOW()
                WHERE id = $1
                """,
                run_id,
            )

        await self._execute_query(query, "Failed to mark scraper run completed")

    async def mark_scraper_run_failed(self, run_id: str, error_message: str) -> None:
        """Mark run as failed with error message."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_runs
                SET status = 'failed',
                    error_message = $2,
                    completed_at = NOW()
                WHERE id = $1
                """,
                run_id,
                error_message,
            )

        await self._execute_query(query, "Failed to mark scraper run failed")

    async def get_scraper_run_by_id(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get scraper run by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM scraper_runs WHERE id = $1",
                run_id,
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch scraper run")

    async def get_scraper_runs(
        self,
        source: Optional[str] = None,
        status: Optional[str] = None,
        days: int = 7,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get scraper runs with optional filters.

        Returns:
            List of run dicts ordered by started_at DESC
        """

        async def query(conn):
            where_clauses = ["started_at >= NOW() - INTERVAL '1 day' * $1"]
            params: List[Any] = [days, limit]
            param_idx = 3

            if source:
                where_clauses.append(f"source = ${param_idx}")
                params.append(source)
                param_idx += 1

            if status:
                where_clauses.append(f"status = ${param_idx}")
                params.append(status)
                param_idx += 1

            where_sql = " AND ".join(where_clauses)

            rows = await conn.fetch(
                f"""
                SELECT * FROM scraper_runs
                WHERE {where_sql}
                ORDER BY started_at DESC
                LIMIT $2
                """,
                *params,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch scraper runs")

    async def get_scraper_run_stats(self, days: int = 30) -> Dict[str, Any]:
        """
        Get aggregate statistics for scraper runs.

        Returns:
            Dict with aggregate stats
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) as total_runs,
                    COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_runs,
                    COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_runs,
                    COUNT(CASE WHEN status = 'running' THEN 1 END) as running_runs,
                    COALESCE(SUM(signals_scraped), 0) as total_scraped,
                    COALESCE(SUM(signals_uploaded), 0) as total_uploaded,
                    COALESCE(SUM(duplicates_skipped), 0) as total_duplicates,
                    COALESCE(SUM(signals_linked), 0) as total_linked,
                    COALESCE(SUM(signals_unlinked), 0) as total_unlinked
                FROM scraper_runs
                WHERE started_at >= NOW() - INTERVAL '1 day' * $1
                """,
                days,
            )

            # By source
            source_rows = await conn.fetch(
                """
                SELECT source, COUNT(*) as run_count,
                       COALESCE(SUM(signals_uploaded), 0) as signals_uploaded
                FROM scraper_runs
                WHERE started_at >= NOW() - INTERVAL '1 day' * $1
                GROUP BY source
                ORDER BY run_count DESC
                """,
                days,
            )
            by_source = {
                r["source"]: {"runs": r["run_count"], "signals": r["signals_uploaded"]}
                for r in source_rows
            }

            return {
                "total_runs": row["total_runs"],
                "completed_runs": row["completed_runs"],
                "failed_runs": row["failed_runs"],
                "running_runs": row["running_runs"],
                "total_scraped": row["total_scraped"],
                "total_uploaded": row["total_uploaded"],
                "total_duplicates": row["total_duplicates"],
                "total_linked": row["total_linked"],
                "total_unlinked": row["total_unlinked"],
                "by_source": by_source,
            }

        return await self._execute_query(query, "Failed to get scraper run stats")


signals_dao = SignalsDAO()
