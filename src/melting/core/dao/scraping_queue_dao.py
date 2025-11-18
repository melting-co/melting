"""Scraping Queue Data Access Object"""

from typing import Optional, List, Dict, Any
from melting.core.dao.base_dao import BaseDAO


class ScrapingQueueDAO(BaseDAO):
    """Data access object for scraping_queue table"""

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

    async def get_status(self, company_id: str) -> Optional[Dict[str, Any]]:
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


# Global singleton instance
scraping_queue_dao = ScrapingQueueDAO()
