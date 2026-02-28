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
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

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
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert len(result["fields"]) == 2
            assert result["fields"][0]["label"] == "#first_name"
            assert result["fields"][0]["value"] == "John"

    @pytest.mark.asyncio
    async def test_snapshot_documents_structure(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        """Snapshot documents only contains cover_letter (resume served separately)."""
        draft = {"fields": []}

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert "cover_letter" in result["documents"]
            assert result["documents"]["cover_letter"] is None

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
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_application_snapshot("user-123", "job-123")

            cl = result["documents"]["cover_letter"]
            assert cl["text"] == "Dear hiring manager..."
            assert cl["generated_at"] == "2026-02-20T10:00:00"

    @pytest.mark.asyncio
    async def test_no_draft_raises_not_found(self, manager, mock_tracking):
        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="No application draft"):
                await manager.get_application_snapshot("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_not_tracked_raises_not_found(self, manager):
        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Job not tracked"):
                await manager.get_application_snapshot("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_snapshot_with_empty_fields(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        """Snapshot with empty fields list returns empty fields."""
        draft = {"fields": []}

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["fields"] == []

    @pytest.mark.asyncio
    async def test_submitted_at_and_applied_at_formatting(
        self, manager, mock_tracking, mock_job, mock_company,
    ):
        draft = {"fields": []}

        with (
            patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
            patch(f"{MODULE}.companies_dao") as mock_companies,
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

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


    @pytest.mark.asyncio
    async def test_no_cover_letter_when_no_documents(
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
        ):
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_application_snapshot("user-123", "job-123")

            assert result["documents"]["cover_letter"] is None
