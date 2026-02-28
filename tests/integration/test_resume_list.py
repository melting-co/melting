"""Tests for ResumeGeneratorManager.list_tailored_resumes pagination"""

from unittest.mock import AsyncMock, patch

import pytest

from melting.core.resume_generator_manager import ResumeGeneratorManager

MODULE = "melting.core.resume_generator_manager"


@pytest.fixture
def manager():
    return ResumeGeneratorManager()


def _make_row(i, total_count=1, **overrides):
    """Helper to build a DAO row with total_count."""
    row = {
        "job_id": f"job-{i}",
        "resume_sections": {
            "header": {"name": f"User {i}", "email": f"user{i}@example.com"},
            "experience": [{"company": f"Co{i}", "title": "Eng", "start_date": "2020", "bullets": ["Did things"]}],
        },
        "resume_style": None,
        "generated_at": f"2026-01-{(i % 28) + 1:02d}T10:00:00",
        "status": "saved",
        "application_state": None,
        "job_title": f"Role {i}",
        "company_id": f"c{i}",
        "company_name": f"Company {i}",
        "company_logo_url": None,
        "total_count": total_count,
    }
    row.update(overrides)
    return row


class TestListTailoredResumes:

    @pytest.mark.asyncio
    async def test_returns_resumes_with_preview(self, manager):
        rows = [_make_row(1, total_count=1, job_title="Software Engineer", company_name="TechCo")]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=rows)
            result = await manager.list_tailored_resumes("user-123")

        assert result["total_count"] == 1
        items = result["items"]
        assert len(items) == 1
        r = items[0]
        assert r["job_id"] == "job-1"
        assert r["job_title"] == "Software Engineer"
        assert r["company_name"] == "TechCo"
        assert isinstance(r["text"], str)
        assert isinstance(r["text_preview"], str)

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_resumes(self, manager):
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=[])
            result = await manager.list_tailored_resumes("user-123")

        assert result["items"] == []
        assert result["total_count"] == 0

    @pytest.mark.asyncio
    async def test_passes_offset_to_dao(self, manager):
        """Offset parameter is forwarded to the DAO."""
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=[])
            await manager.list_tailored_resumes("user-123", limit=10, offset=20)

        mock_dao.get_jobs_with_tailored_resumes.assert_called_once_with(
            "user-123", 10, 20,
        )

    @pytest.mark.asyncio
    async def test_default_limit_is_20(self, manager):
        """Default limit should be 20."""
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=[])
            await manager.list_tailored_resumes("user-123")

        mock_dao.get_jobs_with_tailored_resumes.assert_called_once_with(
            "user-123", 20, 0,
        )

    @pytest.mark.asyncio
    async def test_total_count_reflects_full_dataset(self, manager):
        """total_count shows the full count, not the page size."""
        rows = [_make_row(i, total_count=50) for i in range(20)]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=rows)
            result = await manager.list_tailored_resumes("user-123", limit=20, offset=0)

        assert len(result["items"]) == 20
        assert result["total_count"] == 50

    @pytest.mark.asyncio
    async def test_multiple_resumes(self, manager):
        rows = [_make_row(i, total_count=3) for i in range(3)]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_tailored_resumes = AsyncMock(return_value=rows)
            result = await manager.list_tailored_resumes("user-123")

        assert len(result["items"]) == 3
        assert result["total_count"] == 3
        assert result["items"][0]["job_id"] == "job-0"
        assert result["items"][2]["job_id"] == "job-2"
