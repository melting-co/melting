"""Scraping Data Access Object - combines queue and state management"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO


class ScrapingDAO(BaseDAO):
    """Data access object for scraping operations (queue + state)"""

    # ============================================
    # QUEUE METHODS
    # ============================================

    async def enqueue(
        self,
        company_id: str,
        priority: int = 2
    ) -> Dict[str, Any]:
        """Add company to scraping queue"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO scraping_queue (company_id, priority, status, queued_at)
                VALUES ($1, $2, 'pending', NOW())
                RETURNING *
                """,
                company_id,
                priority
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to enqueue scraping job")

    async def dequeue(self) -> Optional[Dict[str, Any]]:
        """Get highest priority pending job"""
        async def query(conn):
            # Get pending job with highest priority (lowest number)
            row = await conn.fetchrow(
                """
                SELECT * FROM scraping_queue
                WHERE status = 'pending'
                ORDER BY priority ASC, queued_at ASC
                LIMIT 1
                """
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to dequeue scraping job")

    async def mark_in_progress(self, job_id: str) -> None:
        """Mark scraping job as in progress"""
        async def query(conn):
            await conn.execute(
                """
                UPDATE scraping_queue
                SET status = 'in_progress',
                    started_at = NOW(),
                    attempts = attempts + 1
                WHERE id = $1
                """,
                job_id
            )

        await self._execute_query(query, "Failed to mark job in progress")

    async def mark_completed(
        self,
        job_id: str,
        jobs_found: int,
        scraper_used: str
    ) -> None:
        """Mark scraping job as completed"""
        async def query(conn):
            await conn.execute(
                """
                UPDATE scraping_queue
                SET status = 'completed',
                    completed_at = NOW(),
                    jobs_found = $2,
                    scraper_used = $3
                WHERE id = $1
                """,
                job_id,
                jobs_found,
                scraper_used
            )

        await self._execute_query(query, "Failed to mark job completed")

    async def mark_failed(
        self,
        job_id: str,
        error_message: str
    ) -> None:
        """Mark scraping job as failed"""
        async def query(conn):
            await conn.execute(
                """
                UPDATE scraping_queue
                SET status = 'failed',
                    completed_at = NOW(),
                    error_message = $2
                WHERE id = $1
                """,
                job_id,
                error_message
            )

        await self._execute_query(query, "Failed to mark job failed")

    async def get_queue_status(self, company_id: str) -> Optional[Dict[str, Any]]:
        """Get latest scraping status for a company"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM scraping_queue
                WHERE company_id = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                company_id
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to get scraping status")

    async def get_pending_count(self) -> int:
        """Get count of pending scraping jobs"""
        async def query(conn):
            count = await conn.fetchval(
                "SELECT COUNT(*) FROM scraping_queue WHERE status = 'pending'"
            )
            return count or 0

        return await self._execute_query(query, "Failed to get pending count")

    async def cleanup_old_jobs(self, days: int = 30) -> int:
        """Delete completed/failed jobs older than N days"""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM scraping_queue
                WHERE status IN ('completed', 'failed')
                AND completed_at < NOW() - make_interval(days => $1)
                """,
                days
            )
            # Extract count from result string "DELETE N"
            return int(result.split()[-1]) if result else 0

        return await self._execute_query(query, "Failed to cleanup old jobs")

    # ============================================
    # STATE METHODS
    # ============================================

    async def get_last_run(self, scraper_name: str) -> Optional[Dict[str, Any]]:
        """
        Get the last run state for a scraper.

        Args:
            scraper_name: Name of the scraper (e.g., 'startups_gallery')

        Returns:
            Scraper state dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM scraper_state
                WHERE scraper_name = $1
                """,
                scraper_name
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to get scraper state")

    async def update_last_run(
        self,
        scraper_name: str,
        items_processed: int,
        items_queued: int = 0
    ) -> None:
        """
        Update the last run time and stats for a scraper.

        Uses upsert to handle both new and existing scrapers.

        Args:
            scraper_name: Name of the scraper
            items_processed: Number of items processed in this run
            items_queued: Number of items queued for enrichment
        """
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO scraper_state (
                    scraper_name, last_successful_run_at, items_processed, items_queued
                )
                VALUES ($1, NOW(), $2, $3)
                ON CONFLICT (scraper_name) DO UPDATE
                SET last_successful_run_at = NOW(),
                    items_processed = $2,
                    items_queued = $3,
                    updated_at = NOW()
                """,
                scraper_name,
                items_processed,
                items_queued
            )

        await self._execute_query(query, "Failed to update scraper state")

    async def get_cutoff_time(
        self,
        scraper_name: str,
        default_hours_ago: int = 24
    ) -> datetime:
        """
        Get the cutoff time for incremental scraping.

        Returns the last_successful_run_at if available,
        otherwise returns now - default_hours_ago.

        Args:
            scraper_name: Name of the scraper
            default_hours_ago: Default hours to look back if no previous run

        Returns:
            Cutoff datetime for filtering items
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT last_successful_run_at FROM scraper_state
                WHERE scraper_name = $1
                """,
                scraper_name
            )
            if row and row['last_successful_run_at']:
                dt = row['last_successful_run_at']
                # Ensure timezone-aware (UTC)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt

            # No previous run - return default cutoff
            cutoff = await conn.fetchval(
                "SELECT NOW() - make_interval(hours => $1)",
                default_hours_ago
            )
            # Ensure timezone-aware (UTC)
            if cutoff.tzinfo is None:
                cutoff = cutoff.replace(tzinfo=timezone.utc)
            return cutoff

        return await self._execute_query(query, "Failed to get cutoff time")

    async def get_all_states(self) -> List[Dict[str, Any]]:
        """
        Get state for all scrapers.

        Returns:
            List of all scraper states
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM scraper_state
                ORDER BY updated_at DESC
                """
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get all scraper states")

    async def reset_scraper(self, scraper_name: str, hours_ago: int = 24) -> None:
        """
        Reset a scraper's last run time (useful for re-processing).

        Args:
            scraper_name: Name of the scraper
            hours_ago: Set last_successful_run_at to this many hours ago
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_state
                SET last_successful_run_at = NOW() - make_interval(hours => $2),
                    items_processed = 0,
                    items_queued = 0,
                    updated_at = NOW()
                WHERE scraper_name = $1
                """,
                scraper_name,
                hours_ago
            )

        await self._execute_query(query, "Failed to reset scraper state")


# Global singleton instance
scraping_dao = ScrapingDAO()
