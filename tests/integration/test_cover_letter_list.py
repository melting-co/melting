"""Tests for CoverLetterManager.list_cover_letters"""

from unittest.mock import AsyncMock, patch

import pytest

from melting.core.cover_letter_manager import CoverLetterManager

MODULE = "melting.core.cover_letter_manager"


@pytest.fixture
def manager():
    return CoverLetterManager()


class TestListCoverLetters:

    @pytest.mark.asyncio
    async def test_returns_cover_letters_with_preview(self, manager):
        rows = [
            {
                "job_id": "job-1",
                "cover_letter_text": "Dear Hiring Manager, I am excited to apply for the role. " * 10,
                "generated_at": "2026-02-20T10:00:00",
                "status": "applied",
                "application_state": "submitted",
                "job_title": "Software Engineer",
                "company_id": "c1",
                "company_name": "TechCo",
                "company_logo_url": "https://logo.clearbit.com/techco.com",
            },
        ]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert len(result) == 1
        cl = result[0]
        assert cl["job_id"] == "job-1"
        assert cl["job_title"] == "Software Engineer"
        assert cl["company_name"] == "TechCo"
        assert cl["application_state"] == "submitted"
        assert cl["text_preview"].endswith("...")
        assert len(cl["text_preview"]) <= 203
        assert cl["text"] == rows[0]["cover_letter_text"]

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_cover_letters(self, manager):
        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=[])
            result = await manager.list_cover_letters("user-123")

        assert result == []

    @pytest.mark.asyncio
    async def test_short_text_not_truncated(self, manager):
        rows = [
            {
                "job_id": "job-2",
                "cover_letter_text": "Short letter.",
                "generated_at": "2026-02-21T10:00:00",
                "status": "saved",
                "application_state": "draft",
                "job_title": "Designer",
                "company_id": "c2",
                "company_name": "DesignCo",
                "company_logo_url": None,
            },
        ]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert result[0]["text_preview"] == "Short letter."

    @pytest.mark.asyncio
    async def test_multiple_cover_letters(self, manager):
        rows = [
            {
                "job_id": f"job-{i}",
                "cover_letter_text": f"Letter {i}",
                "generated_at": f"2026-02-{20+i}T10:00:00",
                "status": "saved",
                "application_state": None,
                "job_title": f"Role {i}",
                "company_id": f"c{i}",
                "company_name": f"Company {i}",
                "company_logo_url": None,
            }
            for i in range(3)
        ]

        with patch(f"{MODULE}.job_tracking_dao") as mock_dao:
            mock_dao.get_jobs_with_cover_letters = AsyncMock(return_value=rows)
            result = await manager.list_cover_letters("user-123")

        assert len(result) == 3
        assert result[0]["job_id"] == "job-0"
        assert result[2]["job_id"] == "job-2"
