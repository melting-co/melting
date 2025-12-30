"""
Unit tests for background_worker.py

Tests:
- Job processing success flow
- Job timeout handling
- Webhook delivery with retry logic
- Webhook failure after max retries
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from core.background_worker import BackgroundWorker
from core.job_queue import JobQueue, JobStatus


class TestBackgroundWorkerProcessJob:
    """Test job processing functionality."""

    @pytest.mark.asyncio
    async def test_process_job_success(self, job_queue_db: JobQueue, mock_webhook_secret):
        """Successful scrape marks job complete and sends webhook."""
        # Create a job
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={
                "domain": "stripe.com",
                "company_name": "Stripe",
            },
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]

        # Get the job
        job = await job_queue_db.get_next_pending()

        # Create worker and mock dependencies
        worker = BackgroundWorker()

        # Mock fetch_jobs result (now used by background_worker)
        mock_fetch_result = {
            "jobs": [{"title": "Engineer"}],
            "source": "greenhouse_api",
            "career_page_url": "https://stripe.com/jobs",
        }

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch(
                "core.background_worker.fetch_jobs",
                new_callable=AsyncMock,
                return_value=mock_fetch_result,
            ):
                with patch("httpx.AsyncClient") as mock_client_class:
                        # Mock successful webhook response
                        mock_response = MagicMock()
                        mock_response.raise_for_status = MagicMock()
                        mock_client = AsyncMock()
                        mock_client.post = AsyncMock(return_value=mock_response)
                        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                        mock_client.__aexit__ = AsyncMock()
                        mock_client_class.return_value = mock_client

                        await worker._process_job(job)

        # Verify job completed
        updated_job = await job_queue_db.get_job(job_id)
        assert updated_job["status"] == JobStatus.COMPLETED.value
        assert updated_job["webhook_sent"] == 1

    @pytest.mark.asyncio
    async def test_process_job_timeout(self, job_queue_db: JobQueue, mock_webhook_secret):
        """Job exceeding timeout is marked failed."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]
        job = await job_queue_db.get_next_pending()

        worker = BackgroundWorker()
        # Set very short timeout for testing (override the career job timeout)
        worker.JOB_TIMEOUTS["career"] = 0.01

        async def slow_fetch(*args, **kwargs):
            await asyncio.sleep(1)
            return {"jobs": [], "source": "playwright", "career_page_url": None}

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch(
                "core.background_worker.fetch_jobs",
                side_effect=slow_fetch,
            ):
                with patch("httpx.AsyncClient") as mock_client_class:
                    mock_response = MagicMock()
                    mock_response.raise_for_status = MagicMock()
                    mock_client = AsyncMock()
                    mock_client.post = AsyncMock(return_value=mock_response)
                    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                    mock_client.__aexit__ = AsyncMock()
                    mock_client_class.return_value = mock_client

                    await worker._process_job(job)

        updated_job = await job_queue_db.get_job(job_id)
        assert updated_job["status"] == JobStatus.FAILED.value
        assert "timed out" in updated_job["error"].lower()


class TestWebhookDelivery:
    """Test webhook delivery with retry logic."""

    @pytest.mark.asyncio
    async def test_webhook_retry_on_failure(self, job_queue_db: JobQueue, mock_webhook_secret):
        """Webhook retries with exponential backoff."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        job = await job_queue_db.get_next_pending()

        worker = BackgroundWorker()
        worker.WEBHOOK_RETRY_BASE_DELAY = 0.01  # Speed up tests

        # Track retry attempts
        attempt_count = 0

        async def failing_then_success(*args, **kwargs):
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise httpx.ConnectError("Connection refused")
            response = MagicMock()
            response.raise_for_status = MagicMock()
            return response

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch("httpx.AsyncClient") as mock_client_class:
                mock_client = AsyncMock()
                mock_client.post = failing_then_success
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock()
                mock_client_class.return_value = mock_client

                success = await worker._send_webhook(
                    job,
                    {"jobs": [], "career_page_url": None, "source": "playwright"},
                    success=True,
                )

        assert success is True
        assert attempt_count == 3  # 2 failures + 1 success

    @pytest.mark.asyncio
    async def test_webhook_gives_up_after_max_retries(
        self, job_queue_db: JobQueue, mock_webhook_secret
    ):
        """Webhook marked as failed after max retries."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        job_id = result["id"]
        job = await job_queue_db.get_next_pending()

        worker = BackgroundWorker()
        worker.WEBHOOK_RETRY_BASE_DELAY = 0.01  # Speed up tests
        worker.WEBHOOK_RETRIES = 3

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch("httpx.AsyncClient") as mock_client_class:
                mock_client = AsyncMock()
                mock_client.post = AsyncMock(
                    side_effect=httpx.ConnectError("Connection refused")
                )
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock()
                mock_client_class.return_value = mock_client

                success = await worker._send_webhook(
                    job,
                    {"jobs": [], "career_page_url": None, "source": "playwright"},
                    success=True,
                )

        assert success is False

        updated_job = await job_queue_db.get_job(job_id)
        assert updated_job["webhook_sent"] == -1  # Failed


class TestWorkerLifecycle:
    """Test worker start/stop lifecycle."""

    @pytest.mark.asyncio
    async def test_worker_start_and_stop(self):
        """Worker starts and stops gracefully."""
        worker = BackgroundWorker()

        # Worker should not be running initially
        assert worker._running is False
        assert worker._fast_tasks == []
        assert worker._slow_tasks == []

        # Start the worker
        await worker.start()
        assert worker._running is True
        assert len(worker._fast_tasks) == worker.FAST_WORKER_COUNT
        assert len(worker._slow_tasks) == worker.SLOW_WORKER_COUNT

        # Stop the worker
        await worker.stop()
        assert worker._running is False
        assert worker._fast_tasks == []
        assert worker._slow_tasks == []

    @pytest.mark.asyncio
    async def test_worker_start_is_idempotent(self):
        """Calling start multiple times doesn't create multiple loops."""
        worker = BackgroundWorker()

        await worker.start()
        first_fast_tasks = worker._fast_tasks.copy()
        first_slow_tasks = worker._slow_tasks.copy()

        await worker.start()  # Should be no-op
        assert worker._fast_tasks == first_fast_tasks
        assert worker._slow_tasks == first_slow_tasks

        await worker.stop()


class TestWebhookPayload:
    """Test webhook payload structure."""

    @pytest.mark.asyncio
    async def test_success_payload_includes_jobs(
        self, job_queue_db: JobQueue, mock_webhook_secret
    ):
        """Successful webhook includes jobs, ats_type, career_page_url."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        job = await job_queue_db.get_next_pending()

        worker = BackgroundWorker()
        captured_payload = None

        async def capture_post(url, json=None, headers=None):
            nonlocal captured_payload
            captured_payload = json
            response = MagicMock()
            response.raise_for_status = MagicMock()
            return response

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch("httpx.AsyncClient") as mock_client_class:
                mock_client = AsyncMock()
                mock_client.post = capture_post
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock()
                mock_client_class.return_value = mock_client

                await worker._send_webhook(
                    job,
                    {
                        "jobs": [{"title": "Engineer"}],
                        "source": "greenhouse_api",
                        "career_page_url": "https://stripe.com/jobs",
                    },
                    success=True,
                )

        assert captured_payload["webhook_api_version"] == "1.0"
        assert captured_payload["status"] == "completed"
        assert captured_payload["company_id"] == "company-123"
        assert captured_payload["jobs"] == [{"title": "Engineer"}]
        assert captured_payload["ats_type"] == "greenhouse_api"
        assert captured_payload["career_page_url"] == "https://stripe.com/jobs"
        assert captured_payload["error"] is None

    @pytest.mark.asyncio
    async def test_failure_payload_includes_error(
        self, job_queue_db: JobQueue, mock_webhook_secret
    ):
        """Failed webhook includes error message."""
        result = await job_queue_db.enqueue(
            job_type="career",
            company_id="company-123",
            payload={"domain": "stripe.com", "company_name": "Stripe"},
            webhook_url="https://example.com/webhook",
        )
        job = await job_queue_db.get_next_pending()

        worker = BackgroundWorker()
        captured_payload = None

        async def capture_post(url, json=None, headers=None):
            nonlocal captured_payload
            captured_payload = json
            response = MagicMock()
            response.raise_for_status = MagicMock()
            return response

        with patch("core.background_worker.job_queue", job_queue_db):
            with patch("httpx.AsyncClient") as mock_client_class:
                mock_client = AsyncMock()
                mock_client.post = capture_post
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock()
                mock_client_class.return_value = mock_client

                await worker._send_webhook(
                    job,
                    {"error": "Connection timeout"},
                    success=False,
                )

        assert captured_payload["webhook_api_version"] == "1.0"
        assert captured_payload["status"] == "failed"
        assert captured_payload["company_id"] == "company-123"
        assert captured_payload["error"] == "Connection timeout"
        # For failures, jobs/ats_type/career_page_url are None (but present)
        assert captured_payload["jobs"] is None
        assert captured_payload["ats_type"] is None
        assert captured_payload["career_page_url"] is None
