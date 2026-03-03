"""
Pending Signals DAO - manages raw extracted signals awaiting company resolution.

Tables accessed:
- pending_signals
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import dict_to_jsonb


class PendingSignalsDAO(BaseDAO):
    """Data access for pending_signals table."""

    async def insert(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Insert a raw signal into pending_signals, skipping duplicates.

        Returns:
            Dict with pending signal data if inserted, None if duplicate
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
                INSERT INTO pending_signals (
                    company_name, company_domain, category, signal_type,
                    source, source_url, title, signal_date, data
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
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

        return await self._execute_query(query, "Failed to insert pending signal")

    async def get_by_id(self, pending_signal_id: str) -> Optional[Dict[str, Any]]:
        """Get pending signal by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM pending_signals WHERE id = $1",
                pending_signal_id,
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch pending signal")

    async def get_pending(
        self,
        source: Optional[str] = None,
        unresolved_only: bool = True,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get pending signals with optional filters.

        Args:
            source: Filter by source identifier
            unresolved_only: Only return signals without company_id
            limit: Max results to return
        """

        async def query(conn):
            if unresolved_only and source:
                rows = await conn.fetch(
                    """
                    SELECT * FROM pending_signals
                    WHERE company_id IS NULL AND source = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    source,
                    limit,
                )
            elif unresolved_only:
                rows = await conn.fetch(
                    """
                    SELECT * FROM pending_signals
                    WHERE company_id IS NULL
                    ORDER BY created_at DESC
                    LIMIT $1
                    """,
                    limit,
                )
            elif source:
                rows = await conn.fetch(
                    """
                    SELECT * FROM pending_signals
                    WHERE source = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    source,
                    limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM pending_signals
                    ORDER BY created_at DESC
                    LIMIT $1
                    """,
                    limit,
                )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch pending signals")

    async def resolve(
        self,
        pending_signal_id: str,
        company_id: str,
        resolution_method: str = "search",
        data_override: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Resolve a pending signal by linking it to a company.

        Updates company_id, resolved_at, resolution_method.
        Optionally merges additional data (e.g., new_job_ids from job discovery).

        Returns:
            Updated pending signal dict
        """

        async def query(conn):
            if data_override:
                # Merge data_override into existing data using jsonb concatenation
                row = await conn.fetchrow(
                    """
                    UPDATE pending_signals
                    SET company_id = $2,
                        resolved_at = NOW(),
                        resolution_method = $3,
                        data = COALESCE(data, '{}'::jsonb) || $4::jsonb
                    WHERE id = $1
                    RETURNING *
                    """,
                    pending_signal_id,
                    company_id,
                    resolution_method,
                    dict_to_jsonb(data_override),
                )
            else:
                row = await conn.fetchrow(
                    """
                    UPDATE pending_signals
                    SET company_id = $2,
                        resolved_at = NOW(),
                        resolution_method = $3
                    WHERE id = $1
                    RETURNING *
                    """,
                    pending_signal_id,
                    company_id,
                    resolution_method,
                )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to resolve pending signal")

    async def promote_to_signals(
        self, pending_signal: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Promote a resolved pending signal to the signals table.

        Inserts into signals with company_id pre-set and processed_at set.
        Uses ON CONFLICT to skip if already promoted.

        Returns:
            Dict with signal data if inserted, None if duplicate
        """

        async def query(conn):
            signal_date = pending_signal.get("signal_date")
            if signal_date and isinstance(signal_date, str):
                try:
                    signal_date = datetime.strptime(signal_date[:10], "%Y-%m-%d").date()
                except ValueError:
                    signal_date = None

            # asyncpg returns JSONB as str (no codec registered)
            # Only convert if it's a dict; if already a string, pass through
            raw_data = pending_signal.get("data")
            data = raw_data if isinstance(raw_data, str) else dict_to_jsonb(raw_data)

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
                pending_signal["company_name"],
                pending_signal.get("company_domain"),
                pending_signal["category"],
                pending_signal["signal_type"],
                pending_signal["source"],
                pending_signal["source_url"],
                pending_signal["title"],
                signal_date,
                data,
                pending_signal["company_id"],
            )
            return dict(row) if row else None

        return await self._execute_query(
            query, "Failed to promote pending signal to signals"
        )


    async def resolve_and_promote(
        self,
        pending_signal_id: str,
        company_id: str,
        company_name: str,
        company_domain: Optional[str],
        resolution_method: str = "search",
        data_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Resolve a pending signal and promote to signals table in one transaction.

        Atomically:
        1. Updates pending_signals with company_id, resolved_at, resolution_method
        2. Inserts into signals with company_id and processed_at set

        Returns:
            Dict with 'pending_signal' and 'signal' (None if dedup skipped)
        """

        async def transaction(conn):
            # Step 1: Resolve the pending signal
            if data_override:
                pending_row = await conn.fetchrow(
                    """
                    UPDATE pending_signals
                    SET company_id = $2,
                        resolved_at = NOW(),
                        resolution_method = $3,
                        data = COALESCE(data, '{}'::jsonb) || $4::jsonb
                    WHERE id = $1
                    RETURNING *
                    """,
                    pending_signal_id,
                    company_id,
                    resolution_method,
                    dict_to_jsonb(data_override),
                )
            else:
                pending_row = await conn.fetchrow(
                    """
                    UPDATE pending_signals
                    SET company_id = $2,
                        resolved_at = NOW(),
                        resolution_method = $3
                    WHERE id = $1
                    RETURNING *
                    """,
                    pending_signal_id,
                    company_id,
                    resolution_method,
                )

            if not pending_row:
                return {"pending_signal": None, "signal": None}

            pending = dict(pending_row)

            # Step 2: Promote to signals table
            signal_date = pending.get("signal_date")
            if signal_date and isinstance(signal_date, str):
                try:
                    signal_date = datetime.strptime(signal_date[:10], "%Y-%m-%d").date()
                except ValueError:
                    signal_date = None

            raw_data = pending.get("data")
            data = raw_data if isinstance(raw_data, str) else dict_to_jsonb(raw_data)

            signal_row = await conn.fetchrow(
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
                company_name,
                company_domain,
                pending["category"],
                pending["signal_type"],
                pending["source"],
                pending["source_url"],
                pending["title"],
                signal_date,
                data,
                company_id,
            )

            return {
                "pending_signal": pending,
                "signal": dict(signal_row) if signal_row else None,
            }

        return await self._execute_in_transaction(
            transaction, "Failed to resolve and promote pending signal"
        )

    async def record_error(
        self,
        pending_signal_id: str,
        error_message: str,
    ) -> None:
        """Increment error_count and set last_error on a pending signal."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE pending_signals
                SET error_count = error_count + 1,
                    last_error = $2
                WHERE id = $1
                """,
                pending_signal_id,
                error_message,
            )

        await self._execute_query(query, "Failed to record pending signal error")


pending_signals_dao = PendingSignalsDAO()
