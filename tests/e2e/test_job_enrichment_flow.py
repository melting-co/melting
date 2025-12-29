"""
E2E tests for job enrichment flow.

Tests:
- Enrich endpoint triggers enrichment
- Webhook processes job detail results
- SSE events are published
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


class TestEnrichEndpoint:
    """Test POST /api/jobs/{job_id}/enrich endpoint.

    Note: These tests run without the scraper microservice, so endpoints
    that try to queue scrapes will fail. We test the validation and error
    handling paths instead.
    """

    async def test_enrich_nonexistent_job_returns_404(self, test_runner):
        """Enrich returns 404 for nonexistent job."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await test_runner.authenticated_client.post(
            f"/api/jobs/{fake_id}/enrich"
        )

        assert response.status_code == 404


class TestJobDetailWebhook:
    """Test POST /api/webhooks/scraper/job-detail-complete endpoint."""

    async def test_webhook_rejects_invalid_auth(self, http_client):
        """Webhook returns 401 for invalid secret."""
        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json={
                "queue_job_id": "q-123",
                "job_id": "j-123",
                "status": "completed",
                "raw_content": "Test content",
            },
            headers={"Authorization": "Bearer wrong-secret"},
        )
        assert response.status_code == 401

    async def test_webhook_handles_failed_status(self, http_client, test_runner):
        """Webhook handles failed scrape status."""
        job_id = test_runner.base_jobs[2]

        # First trigger enrichment to set status to in_progress
        await test_runner.authenticated_client.post(f"/api/jobs/{job_id}/enrich")

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-123",
            "job_id": job_id,
            "status": "failed",
            "raw_content": None,
            "content_type": None,
            "scraper_source": None,
            "error": "Connection timeout",
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    async def test_webhook_handles_empty_content(self, http_client, test_runner):
        """Webhook handles empty content gracefully."""
        job_id = test_runner.base_jobs[3]

        # First trigger enrichment
        await test_runner.authenticated_client.post(f"/api/jobs/{job_id}/enrich")

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-456",
            "job_id": job_id,
            "status": "completed",
            "raw_content": None,  # Empty content
            "content_type": None,
            "scraper_source": "greenhouse",
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        # Should mark as failed due to empty content
        data = response.json()
        assert data["status"] == "success"


class TestWebhookPayloadValidation:
    """Test webhook payload validation."""

    async def test_webhook_requires_job_id(self, http_client):
        """Webhook requires job_id field."""
        payload = {
            "queue_job_id": "q-123",
            "user_id": "u-123",
            "status": "completed",
        }
        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )
        assert response.status_code == 422  # Validation error

    async def test_webhook_requires_valid_status(self, http_client):
        """Webhook requires valid status value."""
        payload = {
            "queue_job_id": "q-123",
            "job_id": "j-123",
            "status": "invalid_status",
        }
        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )
        assert response.status_code == 422  # Validation error


class TestATSFastPathExtraction:
    """
    Test fast path extraction for known ATS sources.

    When scraper_source is a known ATS (ashby, greenhouse, lever, yc, dover),
    the job extractor should skip LLM and extract description directly.

    Note: These tests verify the webhook processing succeeds. The actual
    extraction logic is tested in unit tests (tests/module/test_job_extractor.py).
    """

    # Sample HTML content that would come from each ATS
    SAMPLE_ATS_CONTENT = {
        "ashby": """
            <div class="job-description">
                <h2>About the Role</h2>
                <p>We're looking for a Senior Software Engineer to join our team.</p>
                <h3>Requirements</h3>
                <ul>
                    <li>5+ years of experience with Python</li>
                    <li>Experience with distributed systems</li>
                </ul>
            </div>
        """,
        "greenhouse": """
            <div id="content">
                <h1>Software Engineer</h1>
                <div class="content-intro">
                    <p>Join our engineering team to build scalable systems.</p>
                </div>
                <h2>What you'll do</h2>
                <ul>
                    <li>Design and implement backend services</li>
                    <li>Collaborate with cross-functional teams</li>
                </ul>
            </div>
        """,
        "lever": """
            <div class="posting-headline">
                <h2>Full Stack Developer</h2>
            </div>
            <div class="section-wrapper">
                <div class="section page-centered">
                    <p>We need a versatile developer who can work across the stack.</p>
                </div>
            </div>
        """,
        "yc": """
            <div class="job-posting">
                <h1>Founding Engineer</h1>
                <p>Join our YC-backed startup as a founding engineer.</p>
                <p>You'll have significant ownership and impact.</p>
            </div>
        """,
        "dover": """
            <div class="dover-job-content">
                <h2>DevOps Engineer</h2>
                <p>Help us build and maintain our infrastructure.</p>
                <ul>
                    <li>Kubernetes experience required</li>
                    <li>AWS or GCP experience preferred</li>
                </ul>
            </div>
        """,
    }

    @pytest.mark.parametrize("ats_source", ["ashby", "greenhouse", "lever", "yc", "dover"])
    async def test_fast_path_extraction_for_known_ats(
        self, http_client, test_runner, ats_source
    ):
        """
        Webhook with known ATS source uses fast path extraction (no LLM).

        For each ATS type:
        1. Send webhook with scraper_source set to the ATS name
        2. Verify webhook returns success (200 OK)

        The fast path skips LLM and extracts description directly from HTML.
        """
        # Use a different job for each ATS to avoid conflicts
        job_index = {"ashby": 0, "greenhouse": 1, "lever": 2, "yc": 3, "dover": 0}
        job_id = test_runner.base_jobs[job_index[ats_source]]

        # Get the sample content for this ATS
        raw_content = self.SAMPLE_ATS_CONTENT[ats_source]

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": f"queue-{ats_source}-test",
            "job_id": job_id,
            "status": "completed",
            "raw_content": raw_content,
            "content_type": "html",
            "scraper_source": ats_source,
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200, f"Webhook failed for {ats_source}: {response.text}"
        data = response.json()
        assert data["status"] == "success"

    async def test_fast_path_with_html_content(self, http_client, test_runner):
        """
        Fast path extraction processes HTML content without errors.

        Content with various HTML elements (including script/style tags)
        should be processed successfully.
        """
        job_id = test_runner.base_jobs[1]

        # Content with various HTML elements
        html_content = """
            <div class="job">
                <h1>Test Job Title</h1>
                <p>This is a <strong>test</strong> description.</p>
                <script>alert('should be removed')</script>
                <style>.hidden { display: none; }</style>
                <ul>
                    <li>Requirement 1</li>
                    <li>Requirement 2</li>
                </ul>
            </div>
        """

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-html-strip-test",
            "job_id": job_id,
            "status": "completed",
            "raw_content": html_content,
            "content_type": "html",
            "scraper_source": "greenhouse",  # Known ATS = fast path
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    async def test_playwright_source_triggers_llm_path(self, http_client, test_runner):
        """
        Webhook with 'playwright' source should NOT use fast path.

        Note: This test verifies the webhook accepts the request. In reality,
        playwright source triggers LLM extraction. We just verify it doesn't
        fail immediately (LLM may fail due to quota, but that's separate).
        """
        job_id = test_runner.base_jobs[2]

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-playwright-test",
            "job_id": job_id,
            "status": "completed",
            "raw_content": "Some custom career page content that needs LLM parsing.",
            "content_type": "text",
            "scraper_source": "playwright",  # NOT a known ATS
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        # Should accept the webhook (processing may fail if LLM unavailable)
        assert response.status_code == 200

    async def test_null_source_triggers_llm_path(self, http_client, test_runner):
        """Webhook with null scraper_source should use LLM path (not fast path)."""
        job_id = test_runner.base_jobs[3]

        payload = {
            "webhook_api_version": "1.0",
            "queue_job_id": "queue-null-source-test",
            "job_id": job_id,
            "status": "completed",
            "raw_content": "Job description content without source indicator.",
            "content_type": "text",
            "scraper_source": None,  # No source = LLM path
            "error": None,
        }

        response = await http_client.post(
            "/api/webhooks/scraper/job-detail-complete",
            json=payload,
            headers=webhook_headers(payload),
        )

        # Should accept the webhook
        assert response.status_code == 200
