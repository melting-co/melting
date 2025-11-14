"""Scraping Queue Data Access Object"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from melting.core.common.database import acquire_connection, release_connection
from melting.core.exceptions import SystemOperationException


class ScrapingQueueDAO:
    """Data access object for scraping_queue table"""

    async def enqueue(
        self,
        company_id: str,
        priority: int = 2
    ) -> Dict[str, Any]:
        """Add company to scraping queue"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to enqueue scraping job", e)
        finally:
            await release_connection(managed_conn)

    async def dequeue(self) -> Optional[Dict[str, Any]]:
        """Get highest priority pending job"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to dequeue scraping job", e)
        finally:
            await release_connection(managed_conn)

    async def mark_in_progress(self, job_id: str) -> None:
        """Mark scraping job as in progress"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to mark job in progress", e)
        finally:
            await release_connection(managed_conn)

    async def mark_completed(
        self,
        job_id: str,
        jobs_found: int,
        scraper_used: str
    ) -> None:
        """Mark scraping job as completed"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to mark job completed", e)
        finally:
            await release_connection(managed_conn)

    async def mark_failed(
        self,
        job_id: str,
        error_message: str
    ) -> None:
        """Mark scraping job as failed"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to mark job failed", e)
        finally:
            await release_connection(managed_conn)

    async def get_status(self, company_id: str) -> Optional[Dict[str, Any]]:
        """Get latest scraping status for a company"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException(f"Failed to get scraping status", e)
        finally:
            await release_connection(managed_conn)

    async def get_pending_count(self) -> int:
        """Get count of pending scraping jobs"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM scraping_queue WHERE status = 'pending'"
                )
                return count or 0
        except Exception as e:
            raise SystemOperationException(f"Failed to get pending count", e)
        finally:
            await release_connection(managed_conn)

    async def cleanup_old_jobs(self, days: int = 30) -> int:
        """Delete completed/failed jobs older than N days"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                result = await conn.execute(
                    """
                    DELETE FROM scraping_queue
                    WHERE status IN ('completed', 'failed')
                    AND completed_at < NOW() - make_interval(days => $1)
                    """,
                    days
                )
                # Extract count from result string "DELETE N"
                count = int(result.split()[-1]) if result else 0
                return count
        except Exception as e:
            raise SystemOperationException(f"Failed to cleanup old jobs", e)
        finally:
            await release_connection(managed_conn)


# Global singleton instance
scraping_queue_dao = ScrapingQueueDAO()
