"""
Unit tests for job_queue.py

Tests:
- Job enqueueing and creation
- Duplicate prevention per company
- FIFO ordering (oldest first)
- Status transitions (pending → processing → completed/failed)
- Stale job recovery
- Old job cleanup
"""

import asyncio
from datetime import datetime, timedelta

import pytest

from core.queue.job_queue import JobQueue, JobStatus


class TestJobQueueEnqueue:
    """Test job enqueueing functionality."""

    @pytest.mark.asyncio
    async def test_enqueue_creates_job(self, job_queue_db: JobQueue):
        """Job is created with PENDING status."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )

        assert result["id"] is not None
        assert result["job_type"] == "career"
        assert result["company_id"] == "company-123"
        assert result["status"] == JobStatus.PENDING.value
        assert result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_enqueue_prevents_duplicates(self, job_queue_db: JobQueue):
        """Existing pending/processing job for same company returns existing job."""
        # Create first job
        first_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        first_job_id = first_result["id"]

        # Try to create duplicate
        second_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )

        assert second_result["id"] == first_job_id
        assert second_result["is_duplicate"] is True

    @pytest.mark.asyncio
    async def test_different_companies_not_duplicates(self, job_queue_db: JobQueue):
        """Jobs for different companies are not considered duplicates."""
        first_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )

        second_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-456",
            payload={"domain": "notion.so", "company_name": "Notion"},
            webhook_url="https://example.com/webhook",
        )

        assert first_result["id"] != second_result["id"]
        assert first_result["is_duplicate"] is False
        assert second_result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_completed_job_allows_new_enqueue(self, job_queue_db: JobQueue):
        """After job completes, same company can queue new job."""
        # Create and complete first job
        first_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        await job_queue_db.mark_completed(first_result["id"], {"jobs": []})

        # Should be able to queue new job
        second_result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )

        assert second_result["id"] != first_result["id"]
        assert second_result["is_duplicate"] is False


class TestJobQueueFIFO:
    """Test FIFO ordering."""

    @pytest.mark.asyncio
    async def test_get_next_pending_returns_oldest(self, job_queue_db: JobQueue):
        """Jobs are processed in FIFO order."""
        # Create jobs in order
        job1 = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-1",
            payload={"domain": "a.com"},
            webhook_url="https://example.com/webhook",
        )
        await asyncio.sleep(0.01)  # Ensure different timestamps

        job2 = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-2",
            payload={"domain": "b.com"},
            webhook_url="https://example.com/webhook",
        )

        # First pending should be oldest
        next_job = await job_queue_db.get_next_pending()
        assert next_job["id"] == job1["id"]

    @pytest.mark.asyncio
    async def test_get_next_pending_returns_none_when_empty(self, job_queue_db: JobQueue):
        """Returns None when no pending jobs."""
        result = await job_queue_db.get_next_pending()
        assert result is None


class TestJobStatusTransitions:
    """Test job status transitions."""

    @pytest.mark.asyncio
    async def test_mark_processing_updates_status(self, job_queue_db: JobQueue):
        """Job status transitions to PROCESSING."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        await job_queue_db.mark_processing(job_id)

        job = await job_queue_db.get_job(job_id)
        assert job["status"] == JobStatus.PROCESSING.value
        assert job["started_at"] is not None

    @pytest.mark.asyncio
    async def test_mark_completed_stores_result(self, job_queue_db: JobQueue):
        """Completed jobs store result and timestamp."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        await job_queue_db.mark_processing(job_id)
        await job_queue_db.mark_completed(job_id, {"jobs": [{"title": "Engineer"}]})

        job = await job_queue_db.get_job(job_id)
        assert job["status"] == JobStatus.COMPLETED.value
        assert job["completed_at"] is not None
        assert job["result"]["jobs"] == [{"title": "Engineer"}]

    @pytest.mark.asyncio
    async def test_mark_failed_stores_error(self, job_queue_db: JobQueue):
        """Failed jobs store error message."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        await job_queue_db.mark_processing(job_id)
        await job_queue_db.mark_failed(job_id, "Connection timeout")

        job = await job_queue_db.get_job(job_id)
        assert job["status"] == JobStatus.FAILED.value
        assert job["completed_at"] is not None
        assert job["error"] == "Connection timeout"

    @pytest.mark.asyncio
    async def test_mark_webhook_sent_true(self, job_queue_db: JobQueue):
        """Webhook sent status is tracked."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        await job_queue_db.mark_webhook_sent(job_id, sent=True)

        job = await job_queue_db.get_job(job_id)
        assert job["webhook_sent"] == 1

    @pytest.mark.asyncio
    async def test_mark_webhook_sent_false(self, job_queue_db: JobQueue):
        """Failed webhook delivery is tracked."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        await job_queue_db.mark_webhook_sent(job_id, sent=False)

        job = await job_queue_db.get_job(job_id)
        assert job["webhook_sent"] == -1


class TestStaleJobRecovery:
    """Test stale job recovery on startup."""

    @pytest.mark.asyncio
    async def test_recover_stale_jobs_resets_stuck_jobs(self, job_queue_db: JobQueue):
        """Jobs stuck in PROCESSING are reset to PENDING."""
        import aiosqlite

        # Create a job and mark it as processing
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]
        await job_queue_db.mark_processing(job_id)

        # Manually backdate the started_at to make it stale
        # Use SQLite-compatible format (space separator, no microseconds)
        stale_time = (
            datetime.utcnow() - timedelta(seconds=job_queue_db.STALE_THRESHOLD_SECONDS + 60)
        ).strftime('%Y-%m-%d %H:%M:%S')

        async with aiosqlite.connect(job_queue_db.db_path) as db:
            await db.execute(
                "UPDATE scrape_jobs SET started_at = ? WHERE id = ?",
                (stale_time, job_id),
            )
            await db.commit()

        # Recover stale jobs
        recovered = await job_queue_db.recover_stale_jobs()

        assert recovered == 1

        # Job should be back to pending with incremented retry count
        job = await job_queue_db.get_job(job_id)
        assert job["status"] == JobStatus.PENDING.value
        assert job["started_at"] is None
        assert job["retry_count"] == 1

    @pytest.mark.asyncio
    async def test_recover_stale_jobs_ignores_recent(self, job_queue_db: JobQueue):
        """Recently started jobs are not considered stale."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        await job_queue_db.mark_processing(result["id"])

        # Try to recover - should find nothing
        recovered = await job_queue_db.recover_stale_jobs()

        assert recovered == 0


class TestJobCleanup:
    """Test old job cleanup."""

    @pytest.mark.asyncio
    async def test_cleanup_old_jobs_removes_completed(self, job_queue_db: JobQueue):
        """Completed/failed jobs older than threshold are deleted."""
        import aiosqlite

        # Create and complete a job
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]
        await job_queue_db.mark_completed(job_id, {"jobs": []})

        # Backdate the completed_at to make it old
        old_time = (datetime.utcnow() - timedelta(days=10)).isoformat()
        async with aiosqlite.connect(job_queue_db.db_path) as db:
            await db.execute(
                "UPDATE scrape_jobs SET completed_at = ? WHERE id = ?",
                (old_time, job_id),
            )
            await db.commit()

        # Cleanup
        deleted = await job_queue_db.cleanup_old_jobs(days=7)

        assert deleted == 1

        # Job should be gone
        job = await job_queue_db.get_job(job_id)
        assert job is None

    @pytest.mark.asyncio
    async def test_cleanup_preserves_pending_jobs(self, job_queue_db: JobQueue):
        """Pending jobs are not deleted regardless of age."""
        import aiosqlite

        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        # Backdate the created_at
        old_time = (datetime.utcnow() - timedelta(days=30)).isoformat()
        async with aiosqlite.connect(job_queue_db.db_path) as db:
            await db.execute(
                "UPDATE scrape_jobs SET created_at = ? WHERE id = ?",
                (old_time, job_id),
            )
            await db.commit()

        # Cleanup should not delete pending jobs
        deleted = await job_queue_db.cleanup_old_jobs(days=7)

        assert deleted == 0

        job = await job_queue_db.get_job(job_id)
        assert job is not None


class TestQueueStats:
    """Test queue statistics."""

    @pytest.mark.asyncio
    async def test_get_queue_stats(self, job_queue_db: JobQueue):
        """Queue stats reflect job counts by status."""
        # Create jobs in different states
        job1 = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-1",
            payload={},
            webhook_url="https://example.com/webhook",
        )
        job2 = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-2",
            payload={},
            webhook_url="https://example.com/webhook",
        )
        job3 = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-3",
            payload={},
            webhook_url="https://example.com/webhook",
        )

        await job_queue_db.mark_processing(job2["id"])
        await job_queue_db.mark_completed(job3["id"], {"jobs": []})

        stats = await job_queue_db.get_queue_stats()

        assert stats[JobStatus.PENDING.value] == 1
        assert stats[JobStatus.PROCESSING.value] == 1
        assert stats[JobStatus.COMPLETED.value] == 1
        assert stats[JobStatus.FAILED.value] == 0
