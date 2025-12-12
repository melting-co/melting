"""Enrichment Queue Data Access Object"""

import json
from datetime import date
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict


class EnrichmentQueueDAO(BaseDAO):
    """Data access object for enrichment_queue table"""

    async def create(
        self,
        company_name: str,
        company_domain: Optional[str],
        sources: List[str],
        profile_url: Optional[str] = None,
        source_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Add company to enrichment queue.

        Args:
            company_name: Name of the company
            company_domain: Domain of the company (e.g., 'stripe.com')
            sources: List of sources where company was found (e.g., ['startups_gallery_news'])
            profile_url: URL to company profile on source site
            source_data: Additional metadata from source

        Returns:
            Created queue item
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO enrichment_queue (
                    company_name, company_domain, sources, profile_url, source_data, status
                )
                VALUES ($1, $2, $3, $4, $5, 'pending')
                RETURNING *
                """,
                company_name,
                company_domain,
                sources,
                profile_url,
                json.dumps(source_data or {})
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to create enrichment queue item")

    async def get_pending(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get pending items from queue ordered by creation time.

        Args:
            limit: Maximum number of items to return

        Returns:
            List of pending queue items
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM enrichment_queue
                WHERE status = 'pending'
                ORDER BY created_at ASC
                LIMIT $1
                """,
                limit
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get pending queue items")

    async def mark_processing(self, item_id: str) -> None:
        """Mark item as processing (in progress)."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE enrichment_queue
                SET status = 'processing',
                    started_at = NOW()
                WHERE id = $1
                """,
                item_id
            )

        await self._execute_query(query, "Failed to mark item as processing")

    async def mark_completed(
        self,
        item_id: str,
        company_id: str,
        jobs_found: int
    ) -> None:
        """
        Mark item as completed with results.

        Args:
            item_id: Queue item ID
            company_id: ID of created/matched company in companies table
            jobs_found: Number of jobs discovered
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE enrichment_queue
                SET status = 'completed',
                    completed_at = NOW(),
                    company_id = $2,
                    jobs_found = $3
                WHERE id = $1
                """,
                item_id,
                company_id,
                jobs_found
            )

        await self._execute_query(query, "Failed to mark item as completed")

    async def mark_failed(
        self,
        item_id: str,
        error_message: str
    ) -> None:
        """
        Mark item as failed with error message.

        Args:
            item_id: Queue item ID
            error_message: Description of failure
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE enrichment_queue
                SET status = 'failed',
                    completed_at = NOW(),
                    error_message = $2,
                    retry_count = retry_count + 1
                WHERE id = $1
                """,
                item_id,
                error_message
            )

        await self._execute_query(query, "Failed to mark item as failed")

    async def mark_skipped(
        self,
        item_id: str,
        reason: str
    ) -> None:
        """
        Mark item as skipped (e.g., company already exists).

        Args:
            item_id: Queue item ID
            reason: Reason for skipping
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE enrichment_queue
                SET status = 'skipped',
                    completed_at = NOW(),
                    error_message = $2
                WHERE id = $1
                """,
                item_id,
                reason
            )

        await self._execute_query(query, "Failed to mark item as skipped")

    async def exists_for_today(self, company_domain: str) -> bool:
        """
        Check if company domain is already queued today.

        Args:
            company_domain: Domain to check

        Returns:
            True if domain already queued today
        """
        async def query(conn):
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM enrichment_queue
                WHERE company_domain = $1
                AND created_at::date = CURRENT_DATE
                """,
                company_domain
            )
            return count > 0

        return await self._execute_query(query, "Failed to check queue existence")

    async def get_stats_for_date(self, report_date: date) -> Dict[str, int]:
        """
        Get queue statistics for a specific date.

        Args:
            report_date: Date to get stats for

        Returns:
            Dict with counts by status
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT status, COUNT(*) as count
                FROM enrichment_queue
                WHERE created_at::date = $1
                GROUP BY status
                """,
                report_date
            )
            stats = {
                'pending': 0,
                'processing': 0,
                'completed': 0,
                'failed': 0,
                'skipped': 0,
                'total': 0
            }
            for row in rows:
                stats[row['status']] = row['count']
                stats['total'] += row['count']
            return stats

        return await self._execute_query(query, "Failed to get queue stats")

    async def get_completed_for_date(self, report_date: date) -> List[Dict[str, Any]]:
        """
        Get completed items for a specific date.

        Args:
            report_date: Date to get items for

        Returns:
            List of completed queue items with company info
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT eq.*, c.name as company_name_resolved, c.domain as company_domain_resolved
                FROM enrichment_queue eq
                LEFT JOIN companies c ON eq.company_id = c.id
                WHERE eq.created_at::date = $1
                AND eq.status = 'completed'
                ORDER BY eq.completed_at DESC
                """,
                report_date
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get completed items")

    async def cleanup_old_items(self, days: int = 30) -> int:
        """
        Delete old completed/failed/skipped items.

        Args:
            days: Delete items older than this many days

        Returns:
            Number of items deleted
        """
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM enrichment_queue
                WHERE status IN ('completed', 'failed', 'skipped')
                AND created_at < NOW() - make_interval(days => $1)
                """,
                days
            )
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to cleanup old items")


# Global singleton instance
enrichment_queue_dao = EnrichmentQueueDAO()
