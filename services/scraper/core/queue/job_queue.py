"""
SQLite-based Job Queue

Persistent queue for scrape jobs with WAL mode for concurrent access.
Uses aiosqlite for async operations.
"""

import asyncio
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from core.infrastructure.logging import logger
from core.models import JobStatus


SCHEMA = """
CREATE TABLE IF NOT EXISTS scrape_jobs (
    id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    company_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    webhook_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    result TEXT,
    error TEXT,
    retry_count INTEGER DEFAULT 0,
    webhook_sent INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON scrape_jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_company_status ON scrape_jobs(company_id, status);
"""


class JobQueue:
    """SQLite-based persistent job queue."""

    MAX_RETRIES = 3
    STALE_THRESHOLD_SECONDS = 300  # 5 minutes

    def __init__(self):
        db_path = os.getenv("JOB_QUEUE_DB_PATH", "/app/data/jobs.db")
        self.db_path = Path(db_path)
        self._lock = asyncio.Lock()

    async def initialize(self) -> None:
        """Initialize DB with WAL mode for concurrent access."""
        # Ensure directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA busy_timeout=5000")
            await db.executescript(SCHEMA)
            await db.commit()

        logger.info(f"Job queue initialized at {self.db_path}")

    async def enqueue(
        self,
        job_type: str,
        payload: dict,
        webhook_url: str,
        company_id: str,
    ) -> dict:
        """
        Enqueue job with duplicate prevention per company.

        Returns:
            {id, job_type, company_id, status, is_duplicate}
        """
        # Check for existing pending/processing job for same company AND job type
        existing = await self._get_pending_job_for_company(company_id, job_type)
        if existing:
            logger.info(f"Duplicate {job_type} job prevented for company {company_id}, returning existing job {existing['id']}")
            return {
                "id": existing["id"],
                "job_type": existing["job_type"],
                "company_id": existing["company_id"],
                "status": existing["status"],
                "is_duplicate": True,
            }

        # Create new job
        job_id = str(uuid.uuid4())
        # Use SQLite-compatible format (space separator, matches datetime() function)
        created_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO scrape_jobs (id, job_type, company_id, payload, webhook_url, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (job_id, job_type, company_id, json.dumps(payload), webhook_url, JobStatus.PENDING.value, created_at),
            )
            await db.commit()

        logger.info(f"Job {job_id} enqueued for company {company_id}")

        return {
            "id": job_id,
            "job_type": job_type,
            "company_id": company_id,
            "status": JobStatus.PENDING.value,
            "is_duplicate": False,
        }

    async def _get_pending_job_for_company(self, company_id: str, job_type: str) -> Optional[dict]:
        """Check if company already has a pending/processing job of the same type."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, job_type, company_id, status
                FROM scrape_jobs
                WHERE company_id = ? AND job_type = ? AND status IN (?, ?)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (company_id, job_type, JobStatus.PENDING.value, JobStatus.PROCESSING.value),
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def get_next_pending(self, job_types: Optional[list] = None) -> Optional[dict]:
        """
        Atomically claim the oldest pending job (FIFO).

        This method SELECT + UPDATE in a single transaction to prevent
        race conditions when multiple workers poll the queue.

        Args:
            job_types: Optional list of job types to filter. If None, returns any pending job.

        Returns:
            Job dict with status already set to 'processing', or None if no jobs available.
        """
        import json

        started_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row

                # Build the SELECT query
                if job_types:
                    placeholders = ",".join("?" * len(job_types))
                    select_query = f"""
                        SELECT id FROM scrape_jobs
                        WHERE status = ? AND job_type IN ({placeholders})
                        ORDER BY created_at ASC
                        LIMIT 1
                    """
                    select_params = [JobStatus.PENDING.value] + job_types
                else:
                    select_query = """
                        SELECT id FROM scrape_jobs
                        WHERE status = ?
                        ORDER BY created_at ASC
                        LIMIT 1
                    """
                    select_params = [JobStatus.PENDING.value]

                # Find the job
                async with db.execute(select_query, select_params) as cursor:
                    row = await cursor.fetchone()
                    if not row:
                        return None
                    job_id = row["id"]

                # Atomically claim it by updating status
                await db.execute(
                    """
                    UPDATE scrape_jobs
                    SET status = ?, started_at = ?
                    WHERE id = ? AND status = ?
                    """,
                    (JobStatus.PROCESSING.value, started_at, job_id, JobStatus.PENDING.value),
                )
                await db.commit()

                # Verify we claimed it (another worker might have beaten us)
                if db.total_changes == 0:
                    # Someone else claimed it, try again
                    return None

                # Fetch the full job data
                async with db.execute(
                    "SELECT * FROM scrape_jobs WHERE id = ?",
                    (job_id,),
                ) as cursor:
                    row = await cursor.fetchone()
                    if not row:
                        return None

                    job = dict(row)
                    job["payload"] = json.loads(job["payload"])
                    if job["result"]:
                        job["result"] = json.loads(job["result"])
                    return job

    async def mark_processing(self, job_id: str) -> None:
        """Mark job as processing."""
        started_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE scrape_jobs
                SET status = ?, started_at = ?
                WHERE id = ?
                """,
                (JobStatus.PROCESSING.value, started_at, job_id),
            )
            await db.commit()

        logger.info(f"Job {job_id} marked as processing")

    async def mark_completed(self, job_id: str, result: dict) -> None:
        """Mark job as completed with result."""
        import json

        completed_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE scrape_jobs
                SET status = ?, completed_at = ?, result = ?
                WHERE id = ?
                """,
                (JobStatus.COMPLETED.value, completed_at, json.dumps(result), job_id),
            )
            await db.commit()

        logger.info(f"Job {job_id} marked as completed")

    async def mark_failed(self, job_id: str, error: str) -> None:
        """Mark job as failed with error message."""
        completed_at = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE scrape_jobs
                SET status = ?, completed_at = ?, error = ?
                WHERE id = ?
                """,
                (JobStatus.FAILED.value, completed_at, error, job_id),
            )
            await db.commit()

        logger.error(f"Job {job_id} marked as failed: {error}")

    async def mark_webhook_sent(self, job_id: str, sent: bool) -> None:
        """Mark whether webhook was successfully sent."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE scrape_jobs
                SET webhook_sent = ?
                WHERE id = ?
                """,
                (1 if sent else -1, job_id),
            )
            await db.commit()

    async def get_job(self, job_id: str) -> Optional[dict]:
        """Fetch job with parsed payload and result JSON fields."""
        import json

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM scrape_jobs WHERE id = ?",
                (job_id,),
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None

                job = dict(row)
                job["payload"] = json.loads(job["payload"])
                if job["result"]:
                    job["result"] = json.loads(job["result"])
                return job

    async def get_queue_stats(self) -> dict:
        """Get queue statistics."""
        async with aiosqlite.connect(self.db_path) as db:
            stats = {}
            for status in JobStatus:
                async with db.execute(
                    "SELECT COUNT(*) FROM scrape_jobs WHERE status = ?",
                    (status.value,),
                ) as cursor:
                    row = await cursor.fetchone()
                    stats[status.value] = row[0] if row else 0

            return stats

    async def recover_stale_jobs(self) -> int:
        """
        Reset jobs stuck in 'processing' state.
        Called on startup. Returns count of recovered jobs.
        """
        async with aiosqlite.connect(self.db_path) as db:
            # Find stale jobs
            async with db.execute(
                """
                SELECT COUNT(*) FROM scrape_jobs
                WHERE status = ?
                  AND started_at < datetime('now', ? || ' seconds')
                """,
                (JobStatus.PROCESSING.value, f"-{self.STALE_THRESHOLD_SECONDS}"),
            ) as cursor:
                row = await cursor.fetchone()
                count = row[0] if row else 0

            if count > 0:
                # Reset them to pending with incremented retry count
                await db.execute(
                    """
                    UPDATE scrape_jobs
                    SET status = ?, started_at = NULL, retry_count = retry_count + 1
                    WHERE status = ?
                      AND started_at < datetime('now', ? || ' seconds')
                    """,
                    (JobStatus.PENDING.value, JobStatus.PROCESSING.value, f"-{self.STALE_THRESHOLD_SECONDS}"),
                )
                await db.commit()

                logger.warning(f"Recovered {count} stale jobs")

            return count

    async def cleanup_old_jobs(self, days: int = 7) -> int:
        """Remove completed/failed jobs older than specified days."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """
                SELECT COUNT(*) FROM scrape_jobs
                WHERE status IN (?, ?)
                  AND completed_at < datetime('now', ? || ' days')
                """,
                (JobStatus.COMPLETED.value, JobStatus.FAILED.value, f"-{days}"),
            ) as cursor:
                row = await cursor.fetchone()
                count = row[0] if row else 0

            if count > 0:
                await db.execute(
                    """
                    DELETE FROM scrape_jobs
                    WHERE status IN (?, ?)
                      AND completed_at < datetime('now', ? || ' days')
                    """,
                    (JobStatus.COMPLETED.value, JobStatus.FAILED.value, f"-{days}"),
                )
                await db.commit()

            return count

    async def get_undelivered_results(
        self,
        since_hours: int = 24,
        company_ids: Optional[list] = None,
    ) -> list:
        """
        Get completed jobs where webhook delivery failed.

        Used by main app to recover results that weren't delivered.

        Args:
            since_hours: Only look at jobs completed within this many hours
            company_ids: Optional filter by specific company IDs

        Returns:
            List of job dicts with results
        """
        import json

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row

            # Build query based on filters
            query = """
                SELECT id, job_type, company_id, status, result, error,
                       created_at, completed_at, webhook_sent
                FROM scrape_jobs
                WHERE webhook_sent != 1
                  AND status IN (?, ?)
                  AND completed_at > datetime('now', ? || ' hours')
            """
            params = [
                JobStatus.COMPLETED.value,
                JobStatus.FAILED.value,
                f"-{since_hours}",
            ]

            if company_ids:
                placeholders = ",".join("?" * len(company_ids))
                query += f" AND company_id IN ({placeholders})"
                params.extend(company_ids)

            query += " ORDER BY completed_at DESC"

            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()

                jobs = []
                for row in rows:
                    job = dict(row)
                    if job["result"]:
                        job["result"] = json.loads(job["result"])
                    jobs.append(job)

                return jobs


# Singleton instance
job_queue = JobQueue()
