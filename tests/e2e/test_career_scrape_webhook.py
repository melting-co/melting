"""
E2E tests for career scrape webhook endpoint.

Tests:
- Webhook authentication (rejects invalid secret)
- Successful scrape webhook processing
- Failed scrape webhook processing
"""

import hashlib
import hmac
import json
import os

import httpx
import pytest

from .test_helpers import unique_name


# Webhook secret for tests (matches conftest.py default)
TEST_WEBHOOK_SECRET = os.getenv("SCRAPER_WEBHOOK_SECRET", "dev-webhook-secret")


def sign_webhook_payload(payload: dict, secret: str = TEST_WEBHOOK_SECRET) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={signature}"


def webhook_headers(payload: dict, secret: str = TEST_WEBHOOK_SECRET) -> dict:
    """Generate headers for webhook request with auth and signature."""
    return {
        "Authorization": f"Bearer {secret}",
        "X-Webhook-Signature": sign_webhook_payload(payload, secret),
    }


@pytest.fixture
def webhook_client(http_client: httpx.AsyncClient) -> httpx.AsyncClient:
    """HTTP client configured with webhook auth."""
    # Return the same client, tests will add headers manually
    return http_client


class TestWebhookAuthentication:
    """Test webhook endpoint authentication."""

    async def test_webhook_rejects_missing_auth(self, http_client):
        """Webhook returns 401 when Authorization header is missing."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": "test-job-id",
                "company_id": "test-company-id",
                "status": "completed",
                "jobs": [],
            },
        )
        assert response.status_code == 422  # FastAPI validation error (missing header)

    async def test_webhook_rejects_invalid_auth_format(self, http_client):
        """Webhook returns 401 for non-Bearer auth."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": "test-job-id",
                "company_id": "test-company-id",
                "status": "completed",
                "jobs": [],
            },
            headers={"Authorization": "Basic invalidtoken"},
        )
        assert response.status_code == 401

    async def test_webhook_rejects_invalid_secret(self, http_client):
        """Webhook returns 401 for invalid secret."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": "test-job-id",
                "company_id": "test-company-id",
                "status": "completed",
                "jobs": [],
            },
            headers={"Authorization": "Bearer wrong-secret"},
        )
        assert response.status_code == 401


class TestSuccessfulScrapeWebhook:
    """Test webhook processing for successful scrapes."""

    async def test_webhook_accepts_valid_secret(self, http_client, test_runner):
        """Webhook returns 200 for valid secret."""
        # Use the test runner's company
        company_id = test_runner.base_company_id

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "test-job-id",
            "company_id": company_id,
            "status": "completed",
            "jobs": [
                {
                    "title": "Software Engineer",
                    "application_url": f"https://example.com/job/{unique_name('job')}",
                    "location": "San Francisco",
                }
            ],
            "ats_type": "greenhouse_api",
            "career_page_url": "https://example.com/careers",
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    async def test_webhook_creates_jobs(self, http_client, test_runner):
        """Webhook creates jobs for the company."""
        company_id = test_runner.base_company_id
        job_url = f"https://example.com/job/{unique_name('webhook-job')}"

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "test-job-id-2",
            "company_id": company_id,
            "status": "completed",
            "jobs": [
                {
                    "title": "Backend Engineer",
                    "application_url": job_url,
                    "location": "Remote",
                }
            ],
            "ats_type": "lever_api",
            "career_page_url": "https://example.com/careers",
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200

        # Verify job was created by fetching company jobs
        jobs_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}/jobs"
        )
        assert jobs_response.status_code == 200
        jobs_data = jobs_response.json()

        # Find the job we just created
        job_urls = [job["application_url"] for job in jobs_data["data"]["jobs"]]
        assert job_url in job_urls

    async def test_webhook_handles_empty_jobs(self, http_client, test_runner):
        """Webhook handles empty jobs list."""
        company_id = test_runner.base_company_id

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "test-job-id-empty",
            "company_id": company_id,
            "status": "completed",
            "jobs": [],
            "ats_type": None,
            "career_page_url": None,
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"


class TestFailedScrapeWebhook:
    """Test webhook processing for failed scrapes."""

    async def test_webhook_handles_failed_status(self, http_client, test_runner):
        """Webhook handles failed scrape status."""
        company_id = test_runner.base_company_id

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "test-job-id-failed",
            "company_id": company_id,
            "status": "failed",
            "jobs": [],
            "ats_type": None,
            "career_page_url": None,
            "error": "Connection timeout after 30 seconds",
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    async def test_webhook_handles_failed_without_error(self, http_client, test_runner):
        """Webhook handles failed status without error message."""
        company_id = test_runner.base_company_id

        payload = {
            "webhook_api_version": "1.0",
            "job_id": "test-job-id-failed-no-error",
            "company_id": company_id,
            "status": "failed",
            "jobs": [],
            "ats_type": None,
            "career_page_url": None,
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200


class TestWebhookPayloadValidation:
    """Test webhook payload validation."""

    async def test_webhook_requires_job_id(self, http_client):
        """Webhook requires job_id field."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "company_id": "test-company-id",
                "status": "completed",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )
        assert response.status_code == 422  # Validation error

    async def test_webhook_requires_company_id(self, http_client):
        """Webhook requires company_id field."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": "test-job-id",
                "status": "completed",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )
        assert response.status_code == 422  # Validation error

    async def test_webhook_requires_valid_status(self, http_client):
        """Webhook requires valid status value."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": "test-job-id",
                "company_id": "test-company-id",
                "status": "invalid_status",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )
        assert response.status_code == 422  # Validation error
