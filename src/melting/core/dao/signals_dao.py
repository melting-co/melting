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

    async def insert_signal(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Insert a new signal, skipping duplicates (same source + source_url).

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
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                ON CONFLICT (source, source_url) DO NOTHING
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

    async def bulk_insert_signals(
        self, signals: List[Dict[str, Any]]
    ) -> Dict[str, int]:
        """
        Bulk insert signals, skipping duplicates.

        Returns:
            Dict with 'inserted' and 'duplicates_skipped' counts
        """

        async def transaction(conn):
            inserted = 0
            duplicates_skipped = 0

            for data in signals:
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
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    ON CONFLICT (source, source_url) DO NOTHING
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

        Args:
            limit: Maximum number of signals to return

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
        """
        Mark a signal as processed and optionally link it to a company.

        Args:
            signal_id: Signal UUID
            company_id: Optional company UUID to link
        """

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

        Args:
            company_id: Company UUID
            limit: Maximum number of signals to return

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

        Args:
            days: Only include signals from the last N days
            limit: Maximum number of signals to return
            user_id: If provided, marks isTracked for companies the user tracks

        Returns:
            List of signal dicts with isTracked field if user_id provided
        """

        async def query(conn):
            if user_id:
                # Join with company_tracking to get tracking status
                rows = await conn.fetch(
                    """
                    SELECT
                        s.*,
                        ct.user_id IS NOT NULL as is_tracked
                    FROM signals s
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
                    SELECT s.*, FALSE as is_tracked
                    FROM signals s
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
        days: int = 14,
        limit: int = 50,
        category: Optional[str] = None,
        signal_type: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent signals with optional filtering.

        Args:
            days: Only include signals from the last N days
            limit: Maximum number of signals to return
            category: Filter by category (company_funding, company_hiring, market_trend)
            signal_type: Filter by signal_type (funding, new_jobs, news)
            user_id: If provided, marks isTracked for companies the user tracks

        Returns:
            List of signal dicts with isTracked field if user_id provided
        """

        async def query(conn):
            # Build WHERE clauses
            where_clauses = ["s.signal_date >= CURRENT_DATE - INTERVAL '1 day' * $1"]
            params: List[Any] = [days, limit]
            param_idx = 3

            if category:
                where_clauses.append(f"s.category = ${param_idx}")
                params.append(category)
                param_idx += 1

            if signal_type:
                where_clauses.append(f"s.signal_type = ${param_idx}")
                params.append(signal_type)
                param_idx += 1

            where_sql = " AND ".join(where_clauses)

            if user_id:
                params.append(user_id)
                user_param = f"${param_idx}"
                rows = await conn.fetch(
                    f"""
                    SELECT
                        s.*,
                        ct.user_id IS NOT NULL as is_tracked
                    FROM signals s
                    LEFT JOIN company_tracking ct
                        ON s.company_id = ct.company_id
                        AND ct.user_id = {user_param}
                    WHERE {where_sql}
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT $2
                    """,
                    *params,
                )
            else:
                rows = await conn.fetch(
                    f"""
                    SELECT s.*, FALSE as is_tracked
                    FROM signals s
                    WHERE {where_sql}
                    ORDER BY s.signal_date DESC NULLS LAST, s.created_at DESC
                    LIMIT $2
                    """,
                    *params,
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch filtered signals")

    async def get_market_intelligence(
        self,
        days: int = 14,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Get signals that are not linked to any company (general market intelligence).

        Args:
            days: Only include signals from the last N days
            limit: Maximum number of signals to return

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

        Args:
            days: Only include signals from the last N days
            limit: Maximum number of companies to return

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
                    COUNT(CASE WHEN s.signal_type = 'new_jobs' THEN 1 END) as hiring_count,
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


# Singleton instance
signals_dao = SignalsDAO()
