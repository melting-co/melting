"""Tests for JobTrackingManager.get_application_snapshot"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.exceptions import ResourceNotFoundException
from melting.core.job_tracking_manager import JobTrackingManager

MODULE = "melting.core.job_tracking_manager"


@pytest.fixture
def manager():
    return JobTrackingManager()


@pytest.fixture
def mock_tracking():
    tracking = MagicMock()
    tracking.job_id = "job-123"
    tracking.user_id = "user-123"
    tracking.status = "applied"
    tracking.applied_at = datetime(2026, 2, 20, 10, 0, 0, tzinfo=timezone.utc)
    tracking.application_submitted_at = datetime(2026, 2, 20, 10, 5, 0, tzinfo=timezone.utc)
    tracking.form_url = "https://boards.greenhouse.io/company/jobs/123"
    return tracking


@pytest.fixture
def mock_job():
    job = MagicMock()
    job.id = "job-123"
    job.title = "Software Engineer"
    job.company_id = "company-456"
    return job


@pytest.fixture
def mock_company():
    company = MagicMock()
    company.id = "company-456"
    company.name = "TechCo"
    return company


class TestGetApplicationSnapshot:

    @pytest.mark.asyncio
    async def test_snapshot_with_new_format_fields(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fields": [
                {"selector": "#name", "value": "John Doe", "label": "Full Name", "type": "text"},
                {"selector": "#email", "value": "john@example.com", "label": "Email", "type": "email"},
                {"selector": "#resume", "value": None, "label": "Resume", "file_key": "resume"},
            ],
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["job_id"] == "job-123"
            assert result["job_title"] == "Software Engineer"
            assert result["company_name"] == "TechCo"
            assert result["status"] == "applied"
            assert len(result["fields"]) == 3
            assert result["fields"][0] == {
                "label": "Full Name", "value": "John Doe", "type": "text", "file_key": None,
            }
            assert result["fields"][2]["file_key"] == "resume"

    @pytest.mark.asyncio
    async def test_snapshot_with_legacy_fill_values(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fill_values": {
                "#first_name": "John",
                "#last_name": "Doe",
            },
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert len(result["fields"]) == 2
            assert result["fields"][0]["label"] == "#first_name"
            assert result["fields"][0]["value"] == "John"

    @pytest.mark.asyncio
    async def test_snapshot_with_resume(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {"fields": []}
        resume = {
            "gcs_key": "users/user-123/resume/resume.pdf",
            "file_name": "resume.pdf",
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client") as mock_gcs,
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=resume)
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/resume-signed")

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["documents"]["resume"]["file_name"] == "resume.pdf"
            assert result["documents"]["resume"]["download_url"] == "https://storage.googleapis.com/resume-signed"
            mock_gcs.get_signed_url.assert_called_once_with("users/user-123/resume/resume.pdf", 900)

    @pytest.mark.asyncio
    async def test_snapshot_with_cover_letter(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fields": [],
            "documents": {
                "cover_letter": {
                    "text": "Dear hiring manager...",
                    "generated_at": "2026-02-20T10:00:00",
                },
            },
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager") as mock_cl_mgr,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)
            mock_cl_mgr.get_cover_letter_pdf_url = AsyncMock(return_value={
                "url": "https://storage.googleapis.com/cl-signed",
                "filename": "Cover_Letter_TechCo.pdf",
            })

            result = await manager.get_application_snapshot("user-123", "job-123")

            cl = result["documents"]["cover_letter"]
            assert cl["text"] == "Dear hiring manager..."
            assert cl["generated_at"] == "2026-02-20T10:00:00"
            assert cl["download_url"] == "https://storage.googleapis.com/cl-signed"
            assert cl["file_name"] == "Cover_Letter_TechCo.pdf"

    @pytest.mark.asyncio
    async def test_no_draft_raises_not_found(self, manager, mock_tracking):
        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao"),
            patch(f"{MODULE}.users_dao"),
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="No application draft"):
                await manager.get_application_snapshot("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_not_tracked_raises_not_found(self, manager):
        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao"),
            patch(f"{MODULE}.users_dao"),
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Job not tracked"):
                await manager.get_application_snapshot("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_gcs_failure_for_resume_is_graceful(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {"fields": []}
        resume = {"gcs_key": "users/user-123/resume/resume.pdf", "file_name": "resume.pdf"}

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client") as mock_gcs,
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=resume)
            mock_gcs.get_signed_url = AsyncMock(side_effect=Exception("GCS error"))

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["documents"]["resume"] is None

    @pytest.mark.asyncio
    async def test_submitted_at_and_applied_at_formatting(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {"fields": []}

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client"),
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["applied_at"] == "2026-02-20T10:00:00+00:00"
            assert result["submitted_at"] == "2026-02-20T10:05:00+00:00"
            assert result["form_url"] == "https://boards.greenhouse.io/company/jobs/123"


class TestParseDraftFields:

    def test_new_format_fields(self):
        draft = {
            "fields": [
                {"selector": "#name", "value": "John", "label": "Name", "type": "text"},
            ],
        }
        fields = JobTrackingManager._parse_draft_fields(draft)
        assert fields == [{"label": "Name", "value": "John", "type": "text", "file_key": None}]

    def test_legacy_fill_values(self):
        draft = {"fill_values": {"#name": "John", "#age": 30}}
        fields = JobTrackingManager._parse_draft_fields(draft)
        assert len(fields) == 2
        assert fields[0]["label"] == "#name"
        assert fields[0]["value"] == "John"
        assert fields[1]["value"] == "30"

    def test_empty_draft(self):
        assert JobTrackingManager._parse_draft_fields({}) == []


class TestCoverLetterGcsFallback:
    """Cover letter fallback when documents section was overwritten but PDF exists in GCS."""

    @pytest.fixture
    def manager(self):
        return JobTrackingManager()

    @pytest.fixture
    def mock_tracking(self):
        tracking = MagicMock()
        tracking.job_id = "job-123"
        tracking.user_id = "user-123"
        tracking.status = "applied"
        tracking.applied_at = datetime(2026, 2, 20, 10, 0, 0, tzinfo=timezone.utc)
        tracking.application_submitted_at = datetime(2026, 2, 20, 10, 5, 0, tzinfo=timezone.utc)
        tracking.form_url = "https://boards.greenhouse.io/company/jobs/123"
        return tracking

    @pytest.fixture
    def mock_job(self):
        job = MagicMock()
        job.id = "job-123"
        job.title = "Software Engineer"
        job.company_id = "company-456"
        return job

    @pytest.fixture
    def mock_company(self):
        company = MagicMock()
        company.id = "company-456"
        company.name = "TechCo"
        return company

    @pytest.mark.asyncio
    async def test_fallback_to_gcs_when_documents_overwritten(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fields": [
                {"selector": "#resume", "value": None, "label": "Resume", "file_key": "resume"},
                {"selector": "#cover_letter", "value": None, "label": "Cover Letter", "file_key": "cover_letter"},
            ],
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client") as mock_gcs,
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/cl-signed")

            result = await manager.get_application_snapshot("user-123", "job-123")

            cl = result["documents"]["cover_letter"]
            assert cl["download_url"] == "https://storage.googleapis.com/cl-signed"
            assert cl["file_name"] == "Cover_Letter_TechCo.pdf"
            assert cl["text"] is None
            mock_gcs.get_signed_url.assert_called_once_with(
                "users/user-123/applications/job-123/cover_letter.pdf", 900,
            )

    @pytest.mark.asyncio
    async def test_fallback_gcs_failure_is_graceful(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fields": [
                {"selector": "#cl", "value": None, "label": "CL", "file_key": "cover_letter"},
            ],
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client") as mock_gcs,
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)
            mock_gcs.get_signed_url = AsyncMock(side_effect=Exception("Not found"))

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["documents"]["cover_letter"] is None

    @pytest.mark.asyncio
    async def test_no_fallback_when_no_cover_letter_field(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {
            "fields": [
                {"selector": "#name", "value": "John", "label": "Name", "type": "text"},
            ],
        }

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
            patch(f"{MODULE}.users_dao") as mock_users,
            patch(f"{MODULE}.gcs_client") as mock_gcs,
            patch(f"{MODULE}.cover_letter_manager"),
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_users.get_resume = AsyncMock(return_value=None)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["documents"]["cover_letter"] is None
            mock_gcs.get_signed_url.assert_not_called()
