"""Tests for worker.py — in-memory queue, WorkerPool, sanitize_error, sign_payload."""

import asyncio
import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestSanitizeError:
    """sanitize_error converts internal errors to user-safe messages."""

    def test_no_careers_page_found(self):
        from worker import sanitize_error
        result = sanitize_error(Exception("No careers page found for domain example.com"))
        assert result == "Could not find a careers page for this company"

    def test_timeout_error(self):
        from worker import sanitize_error
        result = sanitize_error(Exception("Operation timed out after 180s"))
        assert result == "Job discovery timed out — the site may be slow or blocking automated access"

    def test_timeout_case_insensitive(self):
        from worker import sanitize_error
        result = sanitize_error(Exception("TIMED OUT waiting for selector"))
        assert result == "Job discovery timed out — the site may be slow or blocking automated access"

    def test_generic_error_catch_all(self):
        from worker import sanitize_error
        result = sanitize_error(Exception("Connection refused to OpenAI API"))
        assert result == "Job discovery failed — please try again"

    def test_never_exposes_api_key(self):
        from worker import sanitize_error
        error_with_key = Exception("Error calling OpenAI: api_key='sk-abc123def456'")
        result = sanitize_error(error_with_key)
        assert "sk-abc" not in result
        assert "api_key" not in result

    def test_never_exposes_file_paths(self):
        from worker import sanitize_error
        error_with_path = Exception("FileNotFoundError: /app/data/jobs.db not found")
        result = sanitize_error(error_with_path)
        assert "/app/" not in result
        assert "jobs.db" not in result

    def test_asyncio_timeout_error(self):
        from worker import sanitize_error
        result = sanitize_error(asyncio.TimeoutError())
        assert result == "Job discovery timed out — the site may be slow or blocking automated access"


class TestSignPayload:
    """sign_payload produces HMAC-SHA256 with sorted keys, matching old implementation."""

    def test_basic_signature(self):
        from worker import sign_payload
        payload = {"status": "completed", "job_id": "abc"}
        secret = "test-secret"

        result = sign_payload(payload, secret)

        assert result.startswith("sha256=")

        payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
        assert result == f"sha256={expected}"

    def test_sorted_keys_matter(self):
        """Different key ordering must produce the same signature."""
        from worker import sign_payload
        p1 = {"z": 1, "a": 2}
        p2 = {"a": 2, "z": 1}
        assert sign_payload(p1, "secret") == sign_payload(p2, "secret")

    def test_matches_old_implementation(self):
        """Verify new sign_payload matches the old _sign_payload exactly."""
        from worker import sign_payload

        def old_sign(payload, secret):
            payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            signature = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
            return f"sha256={signature}"

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "queue-123",
            "company_id": "comp-456",
            "status": "completed",
            "jobs": [{"title": "Engineer"}],
            "career_page_url": "https://example.com/careers",
            "ats_type": "greenhouse",
            "error": None,
        }
        secret = "prod-webhook-secret-12345"

        assert sign_payload(payload, secret) == old_sign(payload, secret)


class TestWorkerPoolEnqueue:
    """WorkerPool.enqueue queues jobs and deduplicates by company:type."""

    @pytest.mark.asyncio
    async def test_enqueue_returns_job_id(self):
        from worker import WorkerPool
        pool = WorkerPool()

        result = await pool.enqueue(
            job_type="career",
            company_id="comp-1",
            payload={"domain": "example.com"},
            webhook_url="https://api.melting.live/webhook",
        )

        assert "job_id" in result
        assert result["status"] == "queued"
        assert result["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_enqueue_deduplicates_same_company_and_type(self):
        from worker import WorkerPool
        pool = WorkerPool()

        first = await pool.enqueue(
            job_type="career",
            company_id="comp-1",
            payload={"domain": "example.com"},
            webhook_url="https://api.melting.live/webhook",
        )
        second = await pool.enqueue(
            job_type="career",
            company_id="comp-1",
            payload={"domain": "example.com"},
            webhook_url="https://api.melting.live/webhook",
        )

        assert second["is_duplicate"] is True
        assert second["job_id"] == first["job_id"]

    @pytest.mark.asyncio
    async def test_different_types_not_deduplicated(self):
        from worker import WorkerPool
        pool = WorkerPool()

        career = await pool.enqueue(
            job_type="career",
            company_id="comp-1",
            payload={"domain": "example.com"},
            webhook_url="https://api.melting.live/webhook",
        )
        detail = await pool.enqueue(
            job_type="job_detail",
            company_id="comp-1",
            payload={"application_url": "https://example.com/jobs/1"},
            webhook_url="https://api.melting.live/webhook",
        )

        assert career["is_duplicate"] is False
        assert detail["is_duplicate"] is False
        assert career["job_id"] != detail["job_id"]

    @pytest.mark.asyncio
    async def test_different_companies_not_deduplicated(self):
        from worker import WorkerPool
        pool = WorkerPool()

        a = await pool.enqueue(
            job_type="career",
            company_id="comp-1",
            payload={},
            webhook_url="https://api.melting.live/webhook",
        )
        b = await pool.enqueue(
            job_type="career",
            company_id="comp-2",
            payload={},
            webhook_url="https://api.melting.live/webhook",
        )

        assert a["is_duplicate"] is False
        assert b["is_duplicate"] is False


class TestWorkerPoolDedupTTL:
    """Dedup entries expire after DEDUP_TTL, preventing permanent blocks."""

    @pytest.mark.asyncio
    async def test_expired_dedup_allows_reenqueue(self):
        from worker import WorkerPool
        pool = WorkerPool()

        first = await pool.enqueue("career", "comp-1", {}, "https://example.com/webhook")
        assert first["is_duplicate"] is False

        # Simulate expiry by backdating the timestamp
        dedup_key = "comp-1:career"
        job_id, _ = pool._active[dedup_key]
        pool._active[dedup_key] = (job_id, time.monotonic() - pool.DEDUP_TTL - 1)

        second = await pool.enqueue("career", "comp-1", {}, "https://example.com/webhook")
        assert second["is_duplicate"] is False
        assert second["job_id"] != first["job_id"]

    @pytest.mark.asyncio
    async def test_non_expired_dedup_still_blocks(self):
        from worker import WorkerPool
        pool = WorkerPool()

        first = await pool.enqueue("career", "comp-1", {}, "https://example.com/webhook")
        second = await pool.enqueue("career", "comp-1", {}, "https://example.com/webhook")

        assert second["is_duplicate"] is True
        assert second["job_id"] == first["job_id"]

    @pytest.mark.asyncio
    async def test_worker_cleanup_removes_dedup_entry(self):
        from worker import WorkerPool
        pool = WorkerPool()

        await pool.enqueue("career", "comp-1", {"domain": "x.com", "company_name": "X"}, "https://example.com/webhook")
        assert "comp-1:career" in pool._active

        mock_result = MagicMock()
        mock_result.jobs = []
        mock_result.career_page_url = None
        mock_result.source = "company_site"

        with patch("worker.discover_jobs", new_callable=AsyncMock, return_value=mock_result), \
             patch.object(pool, "_send_webhook", new_callable=AsyncMock):
            await pool.start()
            # Wait for the worker to process the job
            await asyncio.wait_for(pool._queue.join(), timeout=5.0)
            await pool.stop()

        assert "comp-1:career" not in pool._active


class TestWorkerPoolGetStats:
    """get_stats returns queue size and active job count."""

    @pytest.mark.asyncio
    async def test_empty_pool(self):
        from worker import WorkerPool
        pool = WorkerPool()
        stats = pool.get_stats()
        assert stats == {"queued": 0, "active": 0}

    @pytest.mark.asyncio
    async def test_after_enqueue(self):
        from worker import WorkerPool
        pool = WorkerPool()
        await pool.enqueue("career", "comp-1", {}, "https://example.com/webhook")
        await pool.enqueue("career", "comp-2", {}, "https://example.com/webhook")

        stats = pool.get_stats()
        assert stats["queued"] == 2
        assert stats["active"] == 2


class TestBuildPayload:
    """Webhook payloads must match exact format the main app expects."""

    def _make_pool(self):
        from worker import WorkerPool
        return WorkerPool()

    def _make_job(self, job_type="career", company_id="comp-1", payload=None):
        from worker import QueuedJob
        return QueuedJob(
            id="queue-job-123",
            job_type=job_type,
            company_id=company_id,
            payload=payload or {},
            webhook_url="https://api.melting.live/webhook",
        )

    def test_career_success_payload(self):
        pool = self._make_pool()
        job = self._make_job(job_type="career", company_id="comp-456")
        result = {
            "jobs": [{"title": "Engineer"}],
            "career_page_url": "https://example.com/careers",
            "source": "greenhouse",
        }

        payload = pool._build_payload(job, result, success=True)

        assert payload == {
            "webhook_api_version": "1.0",
            "job_id": "queue-job-123",
            "company_id": "comp-456",
            "status": "completed",
            "jobs": [{"title": "Engineer"}],
            "career_page_url": "https://example.com/careers",
            "ats_type": "greenhouse",
            "error": None,
        }

    def test_career_failure_payload(self):
        pool = self._make_pool()
        job = self._make_job(job_type="career", company_id="comp-456")
        result = {"error": "Could not find a careers page for this company"}

        payload = pool._build_payload(job, result, success=False)

        assert payload == {
            "webhook_api_version": "1.0",
            "job_id": "queue-job-123",
            "company_id": "comp-456",
            "status": "failed",
            "jobs": None,
            "career_page_url": None,
            "ats_type": None,
            "error": "Could not find a careers page for this company",
        }

    def test_job_detail_success_payload(self):
        pool = self._make_pool()
        job = self._make_job(
            job_type="job_detail",
            payload={"job_id": "melting-job-789", "application_url": "https://example.com/jobs/1"},
        )
        result = {
            "content": "Full job description here",
            "content_type": "markdown",
            "source": "lever",
            "job_id": "melting-job-789",
        }

        payload = pool._build_payload(job, result, success=True)

        assert payload == {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-job-123",
            "job_id": "melting-job-789",
            "status": "completed",
            "raw_content": "Full job description here",
            "content_type": "markdown",
            "scraper_source": "lever",
            "error": None,
        }

    def test_job_detail_failure_payload(self):
        pool = self._make_pool()
        job = self._make_job(
            job_type="job_detail",
            payload={"job_id": "melting-job-789", "application_url": "https://example.com/jobs/1"},
        )
        result = {"error": "Job discovery failed — please try again"}

        payload = pool._build_payload(job, result, success=False)

        assert payload == {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-job-123",
            "job_id": "melting-job-789",
            "status": "failed",
            "raw_content": None,
            "content_type": None,
            "scraper_source": None,
            "error": "Job discovery failed — please try again",
        }


class TestWorkerPoolProcess:
    """_process routes career -> discover_jobs, job_detail -> fetch_job_content."""

    @pytest.mark.asyncio
    async def test_career_job_calls_discover_jobs(self):
        from worker import WorkerPool, QueuedJob

        pool = WorkerPool()
        job = QueuedJob(
            id="j1",
            job_type="career",
            company_id="comp-1",
            payload={"domain": "stripe.com", "company_name": "Stripe", "career_page_url": None},
            webhook_url="https://example.com/webhook",
        )

        mock_result = MagicMock()
        mock_result.jobs = [MagicMock()]
        mock_result.jobs[0].model_dump.return_value = {"title": "Engineer", "url": "https://stripe.com/jobs/1"}
        mock_result.career_page_url = "https://stripe.com/jobs"
        mock_result.source = "greenhouse"

        with patch("worker.discover_jobs", new_callable=AsyncMock, return_value=mock_result):
            result = await pool._process(job)

        assert result["jobs"] == [{"title": "Engineer", "url": "https://stripe.com/jobs/1"}]
        assert result["career_page_url"] == "https://stripe.com/jobs"
        assert result["source"] == "greenhouse"

    @pytest.mark.asyncio
    async def test_job_detail_calls_fetch_job_content(self):
        from worker import WorkerPool, QueuedJob

        pool = WorkerPool()
        job = QueuedJob(
            id="j2",
            job_type="job_detail",
            company_id="job-uuid",
            payload={
                "job_id": "melting-job-123",
                "application_url": "https://lever.co/company/abc",
                "scraper_source": "lever",
            },
            webhook_url="https://example.com/webhook",
        )

        mock_content = {
            "content": "Job description markdown",
            "content_type": "markdown",
            "source": "lever",
        }

        with patch("worker.fetch_job_content", new_callable=AsyncMock, return_value=mock_content):
            result = await pool._process(job)

        assert result["content"] == "Job description markdown"
        assert result["job_id"] == "melting-job-123"
        assert result["source"] == "lever"
