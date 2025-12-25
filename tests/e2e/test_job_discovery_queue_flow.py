"""
E2E tests for job discovery queue flow.

Tests the webhook-based job creation flow:
1. Microservice completes scrape and calls webhook
2. Jobs are created and company status is updated

Note: Testing the full discover -> queue flow requires mocking the microservice,
which is complex. These tests focus on the webhook handler which is the critical
integration point.
"""

import os

import pytest

from .test_helpers import unique_name, unique_url


# Webhook secret for tests (matches conftest.py default)
TEST_WEBHOOK_SECRET = os.getenv("SCRAPER_WEBHOOK_SECRET", "dev-webhook-secret")


class TestWebhookCreatesJobs:
    """Test webhook processing creates jobs correctly."""

    @pytest.mark.asyncio
    async def test_webhook_creates_jobs_for_company(self, http_client, test_runner):
        """
        Webhook from microservice creates jobs for the company.
        """
        # Create company
        company = await test_runner.create_test_company(
            "WebhookJobsCo",
            domain="webhookjobsco.com",
        )
        company_id = company["id"]

        job_url_1 = unique_url("webhookjobsco.com", "/jobs/eng-1")
        job_url_2 = unique_url("webhookjobsco.com", "/jobs/pm-1")

        # Simulate webhook from microservice
        webhook_response = await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"webhook-job-{unique_name('id')}",
                "company_id": company_id,
                "status": "completed",
                "jobs": [
                    {
                        "title": "Senior Engineer",
                        "application_url": job_url_1,
                        "location": "Remote",
                        "department": "Engineering",
                    },
                    {
                        "title": "Product Manager",
                        "application_url": job_url_2,
                        "location": "San Francisco",
                    },
                ],
                "source": "greenhouse_api",
                "career_page_url": "https://webhookjobsco.com/careers",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        assert webhook_response.status_code == 200

        # Verify jobs were created
        jobs_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}/jobs"
        )
        assert jobs_response.status_code == 200
        jobs_data = jobs_response.json()

        job_titles = [job["title"] for job in jobs_data["data"]["jobs"]]
        assert "Senior Engineer" in job_titles
        assert "Product Manager" in job_titles

    @pytest.mark.asyncio
    async def test_webhook_updates_company_status_to_completed(
        self, http_client, test_runner
    ):
        """
        Webhook updates company scrape status to 'completed'.
        """
        company = await test_runner.create_test_company(
            "StatusCompleteCo",
            domain="statuscompleteco.com",
        )
        company_id = company["id"]

        # Simulate successful webhook with jobs
        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"status-job-{unique_name('id')}",
                "company_id": company_id,
                "status": "completed",
                "jobs": [
                    {
                        "title": "Test Job",
                        "application_url": unique_url("statuscompleteco.com", "/jobs/1"),
                    }
                ],
                "source": "lever_api",
                "career_page_url": "https://statuscompleteco.com/careers",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        # Verify company status was updated
        company_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}"
        )
        assert company_response.status_code == 200
        company_data = company_response.json()["data"]

        # Status should be 'completed'
        assert company_data["job_scrape_status"] == "completed"

    @pytest.mark.asyncio
    async def test_webhook_updates_career_page_url(self, http_client, test_runner):
        """
        Webhook updates company's career_page_url.
        """
        company = await test_runner.create_test_company(
            "CareerUrlCo",
            domain="careerurlco.com",
        )
        company_id = company["id"]

        career_url = "https://careersurlco.com/careers"

        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"career-url-job-{unique_name('id')}",
                "company_id": company_id,
                "status": "completed",
                "jobs": [],
                "source": "playwright",
                "career_page_url": career_url,
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        company_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}"
        )
        company_data = company_response.json()["data"]

        assert company_data["career_page_url"] == career_url


class TestWebhookHandlesFailure:
    """Test webhook handles failed scrapes correctly."""

    @pytest.mark.asyncio
    async def test_webhook_marks_company_as_failed(self, http_client, test_runner):
        """
        Failed webhook updates company status to 'failed'.
        """
        company = await test_runner.create_test_company(
            "FailedScrapeCo",
            domain="failedscrapeco.com",
        )
        company_id = company["id"]

        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"failed-job-{unique_name('id')}",
                "company_id": company_id,
                "status": "failed",
                "error": "Connection timeout after 30 seconds",
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        company_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}"
        )
        company_data = company_response.json()["data"]

        assert company_data["job_scrape_status"] == "failed"

    @pytest.mark.asyncio
    async def test_webhook_stores_error_message(self, http_client, test_runner):
        """
        Failed webhook stores error message in company.
        """
        company = await test_runner.create_test_company(
            "ErrorMsgCo",
            domain="errormsgco.com",
        )
        company_id = company["id"]

        error_msg = "Browser crashed during scrape"

        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"error-job-{unique_name('id')}",
                "company_id": company_id,
                "status": "failed",
                "error": error_msg,
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        company_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}"
        )
        company_data = company_response.json()["data"]

        assert company_data["job_scrape_error"] == error_msg


class TestWebhookJobDeduplication:
    """Test that webhook doesn't create duplicate jobs."""

    @pytest.mark.asyncio
    async def test_webhook_deduplicates_jobs_by_url(self, http_client, test_runner):
        """
        Multiple webhooks with same job URLs don't create duplicates.
        """
        company = await test_runner.create_test_company(
            "DedupeCo",
            domain="dedupeco.com",
        )
        company_id = company["id"]

        job_url = unique_url("dedupeco.com", "/jobs/unique-job")

        # First webhook
        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"dedupe-job-1-{unique_name('id')}",
                "company_id": company_id,
                "status": "completed",
                "jobs": [
                    {
                        "title": "Engineer v1",
                        "application_url": job_url,
                    }
                ],
                "source": "ashby_api",
                "career_page_url": None,
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        # Second webhook with same URL (should update, not duplicate)
        await http_client.post(
            "/api/webhooks/scraper/job-complete",
            json={
                "job_id": f"dedupe-job-2-{unique_name('id')}",
                "company_id": company_id,
                "status": "completed",
                "jobs": [
                    {
                        "title": "Engineer v2",  # Updated title
                        "application_url": job_url,
                    }
                ],
                "source": "ashby_api",
                "career_page_url": None,
            },
            headers={"Authorization": f"Bearer {TEST_WEBHOOK_SECRET}"},
        )

        # Should only have one job with that URL
        jobs_response = await test_runner.authenticated_client.get(
            f"/api/companies/{company_id}/jobs"
        )
        jobs = jobs_response.json()["data"]["jobs"]

        # Count jobs with our specific URL
        matching_jobs = [j for j in jobs if j["application_url"] == job_url]
        assert len(matching_jobs) == 1

        # Should have the updated title
        assert matching_jobs[0]["title"] == "Engineer v2"
