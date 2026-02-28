"""Tests for CoverLetterManager.list_cover_letters"""

from unittest.mock import AsyncMock, patch

import pytest

from melting.core.cover_letter_manager import CoverLetterManager

MODULE = "melting.core.cover_letter_manager"


@pytest.fixture
def manager():
    return CoverLetterManager()


def _make_row(i, total_count=1, **overrides):
    """Helper to build a DAO row with total_count."""
    row = {
        "job_id": f"job-{i}",
        "cover_letter_text": f"Letter {i}",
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


class TestListCoverLetters:

    @pytest.mark.asyncio
    async def test_returns_cover_letters_with_preview(self, manager):
        long_text = "Dear Hiring Manager, I am excited to apply for the role. " * 10
        rows = [
            _make_row(
                1,
                total_count=1,
                cover_letter_text=long_text,
                status="applied",
                application_state="submitted",
                job_title="Software Engineer",
                company_name="TechCo",
                company_logo_url="https://logo.clearbit.com/techco.com",
            ),
        ]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert result["total_count"] == 1
        items = result["items"]
        assert len(items) == 1
        cl = items[0]
        assert cl["job_id"] == "job-1"
        assert cl["job_title"] == "Software Engineer"
        assert cl["company_name"] == "TechCo"
        assert cl["application_state"] == "submitted"
        assert cl["text_preview"].endswith("...")
        assert len(cl["text_preview"]) <= 203
        assert cl["text"] == long_text

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_cover_letters(self, manager):
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=[])
            result = await manager.list_cover_letters("user-123")

        assert result["items"] == []
        assert result["total_count"] == 0

    @pytest.mark.asyncio
    async def test_short_text_not_truncated(self, manager):
        rows = [
            _make_row(
                2,
                total_count=1,
                cover_letter_text="Short letter.",
                status="saved",
                application_state="draft",
                job_title="Designer",
                company_name="DesignCo",
            ),
        ]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert result["items"][0]["text_preview"] == "Short letter."

    @pytest.mark.asyncio
    async def test_multiple_cover_letters(self, manager):
        rows = [_make_row(i, total_count=3) for i in range(3)]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert len(result["items"]) == 3
        assert result["total_count"] == 3
        assert result["items"][0]["job_id"] == "job-0"
        assert result["items"][2]["job_id"] == "job-2"

    @pytest.mark.asyncio
    async def test_passes_offset_to_dao(self, manager):
        """Offset parameter is forwarded to the DAO."""
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=[])
            await manager.list_cover_letters("user-123", limit=10, offset=20)

        mock_dao.get_jobs_with_cover_letters.assert_called_once_with(
            "user-123", 10, 20,
        )

    @pytest.mark.asyncio
    async def test_default_limit_is_20(self, manager):
        """Default limit should be 20."""
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=[])
            await manager.list_cover_letters("user-123")

        mock_dao.get_jobs_with_cover_letters.assert_called_once_with(
            "user-123", 20, 0,
        )

    @pytest.mark.asyncio
    async def test_total_count_reflects_full_dataset(self, manager):
        """total_count shows the full count, not the page size."""
        rows = [_make_row(i, total_count=50) for i in range(20)]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123", limit=20, offset=0)

        assert len(result["items"]) == 20
        assert result["total_count"] == 50
