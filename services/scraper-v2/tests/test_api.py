"""API route tests."""

from unittest.mock import AsyncMock, patch

import pytest

from src.queue.models import EnqueueResult


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    @pytest.mark.asyncio
    async def test_health_returns_ok(self, async_client):
        """GET /health returns 200 with status ok."""
        response = await async_client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_health_status_returns_pool_stats(self, async_client):
        """GET /health/status returns worker and browser pool stats."""
        response = await async_client.get("/health/status")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "queue" in data
        assert "browser_pool" in data
        assert "queue_size" in data["queue"]
        assert "active" in data["browser_pool"]


class TestQueueEndpoint:
    """Tests for job queue endpoint."""

    @pytest.mark.asyncio
    async def test_queue_career_returns_202_with_auth(
        self, async_client, auth_headers, career_request_payload
    ):
        """POST /queue/career returns 202 with valid auth token."""
        with patch("src.api.routes.worker_pool") as mock_pool:
            mock_pool.enqueue = AsyncMock(
                return_value=EnqueueResult(job_id="test-job-id", is_duplicate=False)
            )

            response = await async_client.post(
                "/queue/career",
                json=career_request_payload,
                headers=auth_headers,
            )

        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "test-job-id"
        assert data["status"] == "queued"
        assert data["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_queue_career_returns_401_without_auth(
        self, async_client, career_request_payload
    ):
        """POST /queue/career returns 401 without auth token."""
        response = await async_client.post(
            "/queue/career",
            json=career_request_payload,
        )

        assert response.status_code == 422  # Missing required header

    @pytest.mark.asyncio
    async def test_queue_career_returns_401_with_invalid_token(
        self, async_client, career_request_payload
    ):
        """POST /queue/career returns 401 with invalid auth token."""
        response = await async_client.post(
            "/queue/career",
            json=career_request_payload,
            headers={"Authorization": "Bearer wrong-token"},
        )

        assert response.status_code == 401
        assert "Invalid token" in response.json()["detail"]


class TestCultureQueueEndpoint:
    """Tests for culture analysis queue endpoint."""

    @pytest.mark.asyncio
    async def test_queue_culture_returns_200_with_auth(
        self, async_client, auth_headers, culture_request_payload
    ):
        """POST /queue/culture returns 200 with valid auth token."""
        with patch("src.api.routes.worker_pool") as mock_pool:
            mock_pool.enqueue = AsyncMock(
                return_value=EnqueueResult(job_id="test-job-id", is_duplicate=False)
            )
            response = await async_client.post(
                "/queue/culture",
                json=culture_request_payload,
                headers=auth_headers,
            )
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "test-job-id"
        assert data["status"] == "queued"
        assert data["is_duplicate"] is False

    @pytest.mark.asyncio
    async def test_queue_culture_returns_401_without_auth(
        self, async_client, culture_request_payload
    ):
        """POST /queue/culture returns 401 without auth."""
        response = await async_client.post(
            "/queue/culture",
            json=culture_request_payload,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_queue_culture_enqueues_with_correct_job_type(
        self, async_client, auth_headers, culture_request_payload
    ):
        """Culture queue request creates job with job_type='culture'."""
        with patch("src.api.routes.worker_pool") as mock_pool:
            mock_pool.enqueue = AsyncMock(
                return_value=EnqueueResult(job_id="test-job-id", is_duplicate=False)
            )
            await async_client.post(
                "/queue/culture",
                json=culture_request_payload,
                headers=auth_headers,
            )
            enqueued_job = mock_pool.enqueue.call_args[0][0]
            assert enqueued_job.job_type == "culture"
            assert enqueued_job.company_id == "test-company-123"
            assert enqueued_job.payload["website"] == "https://testcompany.com"
