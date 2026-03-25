"""Worker queue and webhook tests."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, patch

import pytest

from src.config import config
from src.queue.models import QueuedJob
from src.queue.webhook import send_webhook, sign_payload
from src.queue.worker import WorkerPool


class TestWorkerQueue:
    """Tests for worker pool queue."""

    @pytest.mark.asyncio
    async def test_job_is_enqueued_and_processed(self, queued_job):
        """Job is enqueued and processed by worker."""
        pool = WorkerPool()

        result = await pool.enqueue(queued_job)

        assert result.job_id == queued_job.id
        assert result.is_duplicate is False
        assert pool._queue.qsize() == 1

    @pytest.mark.asyncio
    async def test_duplicate_job_within_ttl_is_rejected(self, queued_job):
        """Duplicate job within 10 minutes is rejected (dedup)."""
        pool = WorkerPool()

        first_result = await pool.enqueue(queued_job)
        second_result = await pool.enqueue(queued_job)

        assert first_result.is_duplicate is False
        assert second_result.is_duplicate is True
        assert second_result.job_id == first_result.job_id
        assert pool._queue.qsize() == 1

    @pytest.mark.asyncio
    async def test_duplicate_job_after_ttl_is_accepted(self):
        """Duplicate job after 10 minutes is accepted."""
        pool = WorkerPool()
        pool.DEDUP_TTL = 0.01  # 10ms for test

        job = QueuedJob(
            id="job-1",
            job_type="career",
            company_id="company-1",
            payload={"url": "https://example.com"},
            webhook_url="https://example.com/webhook",
        )

        first_result = await pool.enqueue(job)
        assert first_result.is_duplicate is False

        time.sleep(0.02)

        job2 = QueuedJob(
            id="job-2",
            job_type="career",
            company_id="company-1",
            payload={"url": "https://example.com"},
            webhook_url="https://example.com/webhook",
        )
        second_result = await pool.enqueue(job2)

        assert second_result.is_duplicate is False
        assert second_result.job_id == "job-2"


class TestWebhook:
    """Tests for webhook delivery."""

    def test_webhook_signature_is_hmac_sha256(self):
        """Webhook payload is signed with HMAC-SHA256."""
        payload = {"job_id": "123", "status": "completed"}

        signature = sign_payload(payload)

        assert signature.startswith("sha256=")
        payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        expected = hmac.new(
            config.WEBHOOK_SECRET.encode(),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        assert signature == f"sha256={expected}"

    @pytest.mark.asyncio
    async def test_webhook_sends_with_signature_header(self):
        """Worker sends webhook with HMAC signature on completion."""
        payload = {"job_id": "123", "status": "completed"}

        with patch("src.queue.webhook.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_response = AsyncMock()
            mock_response.raise_for_status = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client_class.return_value = mock_client

            result = await send_webhook("https://example.com/webhook", payload)

            assert result is True
            mock_client.post.assert_called_once()
            call_kwargs = mock_client.post.call_args[1]
            assert "X-Webhook-Signature" in call_kwargs["headers"]
            assert call_kwargs["headers"]["X-Webhook-Signature"].startswith("sha256=")

    @pytest.mark.asyncio
    async def test_webhook_retries_on_failure(self):
        """Webhook delivery retries on failure (up to 3 times)."""
        payload = {"job_id": "123", "status": "completed"}

        with patch("src.queue.webhook.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(side_effect=Exception("Connection failed"))
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client_class.return_value = mock_client

            with patch("src.queue.webhook.asyncio.sleep", new_callable=AsyncMock):
                result = await send_webhook(
                    "https://example.com/webhook",
                    payload,
                    max_retries=3,
                )

            assert result is False
            assert mock_client.post.call_count == 4  # 1 initial + 3 retries


class TestCultureJobType:
    """Tests for culture job type in worker."""

    @pytest.mark.asyncio
    async def test_culture_job_deduplicates_by_company(self):
        """Culture jobs deduplicate by company_id + 'culture'."""
        pool = WorkerPool()
        job1 = QueuedJob(
            id="job-1",
            job_type="culture",
            company_id="company-1",
            payload={"website": "https://example.com", "company_name": "Test"},
            webhook_url="https://example.com/webhook",
        )
        job2 = QueuedJob(
            id="job-2",
            job_type="culture",
            company_id="company-1",
            payload={"website": "https://example.com", "company_name": "Test"},
            webhook_url="https://example.com/webhook",
        )

        first = await pool.enqueue(job1)
        second = await pool.enqueue(job2)

        assert first.is_duplicate is False
        assert second.is_duplicate is True

    @pytest.mark.asyncio
    async def test_culture_job_type_is_routed(self):
        """Worker routes culture job type to _process_culture_job."""
        pool = WorkerPool()
        job = QueuedJob(
            id="job-1",
            job_type="culture",
            company_id="company-1",
            payload={"website": "https://example.com", "company_name": "Test"},
            webhook_url="https://example.com/webhook",
        )
        mock_result = {
            "vibe_tags": ["innovative"],
            "summary": "Great place.",
            "pros": ["Good"],
            "cons": ["Bad"],
            "confidence_score": 0.5,
            "sources_used": ["about_page"],
            "source_urls": ["https://example.com/about"],
        }
        with patch(
            "src.culture.analyzer.analyze_company_culture",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            result = await pool._process_job(job)
            assert "culture_review" in result
            assert result["culture_review"]["vibe_tags"] == ["innovative"]
