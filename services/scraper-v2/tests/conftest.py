"""Pytest configuration and fixtures."""

import asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from src.app import app
from src.config import config
from src.queue.models import QueuedJob
from src.queue.worker import WorkerPool


@pytest.fixture
def sample_career_url() -> str:
    return "https://jobs.ashbyhq.com/test-company"


@pytest.fixture
def sample_company_name() -> str:
    return "Test Company"


@pytest.fixture
def auth_headers() -> dict:
    """Valid authorization headers."""
    return {"Authorization": f"Bearer {config.SCRAPER_AUTH_TOKEN}"}


@pytest.fixture
def career_request_payload() -> dict:
    """Valid career scrape request payload."""
    return {
        "company_id": "test-company-123",
        "company_name": "Test Company",
        "career_page_url": "https://jobs.greenhouse.io/testcompany",
        "webhook_url": "https://example.com/webhook",
    }


@pytest.fixture
def culture_request_payload() -> dict:
    """Valid culture analysis request payload."""
    return {
        "company_id": "test-company-123",
        "company_name": "Test Company",
        "website": "https://testcompany.com",
        "career_page_url": "https://testcompany.com/careers",
        "webhook_url": "https://example.com/webhook",
    }


@pytest.fixture
def queued_job() -> QueuedJob:
    """Sample queued job."""
    return QueuedJob(
        id="job-123",
        job_type="career",
        company_id="test-company-123",
        payload={
            "url": "https://jobs.greenhouse.io/testcompany",
            "company_name": "Test Company",
        },
        webhook_url="https://example.com/webhook",
    )


@pytest.fixture
def mock_worker_pool() -> WorkerPool:
    """Fresh worker pool for testing (not started)."""
    return WorkerPool()


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client for testing FastAPI app."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
def sync_client() -> TestClient:
    """Sync test client for simple tests."""
    return TestClient(app)
