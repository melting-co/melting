"""Tests for ApplicationManager — form extraction, filling, and handler registration."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

MODULE = "melting.core.application_manager"


@pytest.fixture
def mock_deps():
    """Patch all external dependencies for ApplicationManager tests."""
    with (
        patch(f"{MODULE}.extension_connection_manager") as mock_ext,
        patch(f"{MODULE}.companies_dao") as mock_companies,
        patch(f"{MODULE}.job_tracking_dao") as mock_jt_dao,
        patch(f"{MODULE}.users_dao") as mock_users,
        patch(f"{MODULE}.gcs_client") as mock_gcs,
        patch(f"{MODULE}.cover_letter_manager") as mock_cl,
        patch(f"{MODULE}.resume_generator_manager") as mock_resume,
        patch(f"{MODULE}.job_tracking_manager") as mock_jtm,
        patch(f"{MODULE}.task_manager") as mock_tm,
    ):
        yield {
            "ext": mock_ext,
            "companies": mock_companies,
            "jt_dao": mock_jt_dao,
            "users": mock_users,
            "gcs": mock_gcs,
            "cl": mock_cl,
            "resume": mock_resume,
            "jtm": mock_jtm,
            "tm": mock_tm,
        }


@pytest.fixture
def manager():
    from melting.core.application_manager import ApplicationManager
    return ApplicationManager()


@pytest.fixture
def mock_job():
    job = MagicMock()
    job.id = "job-1"
    job.title = "Software Engineer"
    job.company_id = "comp-1"
    job.application_url = "https://example.com/apply"
    return job


@pytest.fixture
def mock_tracking():
    tracking = MagicMock()
    tracking.status = "saved"
    tracking.application_state = "draft"
    return tracking


class TestHandlerRegistration:
    """Handlers should be registered at module import time."""

    def test_check_draft_handler_registered(self):
        from melting.core.application_manager import _handle_check_draft
        assert callable(_handle_check_draft)

    def test_form_submitted_handler_registered(self):
        from melting.core.application_manager import _handle_form_submitted
        assert callable(_handle_form_submitted)


class TestHandleCheckDraft:
    """_handle_check_draft should look up draft and return draft_result."""

    @pytest.mark.asyncio
    async def test_returns_draft_result_with_draft(self, mock_deps, manager):
        from melting.core.application_manager import _handle_check_draft

        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(return_value={
            "job_id": "job-1",
            "job_title": "Engineer",
            "company_name": "Acme",
            "application_draft": {"fields": [{"selector": "#name", "value": "John", "label": "Name"}]},
        })
        mock_deps["users"].get_resume = AsyncMock(return_value=None)

        result = await _handle_check_draft("user-1", {
            "url": "https://example.com/apply",
            "correlation_id": "corr-1",
        })

        assert result["type"] == "draft_result"
        assert result["correlation_id"] == "corr-1"
        assert result["has_draft"] is True
        assert result["draft"] is not None

    @pytest.mark.asyncio
    async def test_returns_no_draft(self, mock_deps, manager):
        from melting.core.application_manager import _handle_check_draft

        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(return_value=None)

        result = await _handle_check_draft("user-1", {
            "url": "https://example.com/apply",
            "correlation_id": "corr-1",
        })

        assert result["has_draft"] is False
        assert result["draft"] is None

    @pytest.mark.asyncio
    async def test_falls_back_to_original_url(self, mock_deps, manager):
        from melting.core.application_manager import _handle_check_draft

        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(side_effect=[
            None,
            {
                "job_id": "job-1",
                "job_title": "Engineer",
                "company_name": "Acme",
                "application_draft": {"fields": [{"selector": "#name", "value": "John", "label": "Name"}]},
            },
        ])
        mock_deps["users"].get_resume = AsyncMock(return_value=None)

        result = await _handle_check_draft("user-1", {
            "url": "https://redirect.com/apply",
            "original_url": "https://example.com/apply",
            "correlation_id": "corr-1",
        })

        assert result["has_draft"] is True


class TestHandleFormSubmitted:
    """_handle_form_submitted should mark job as applied."""

    @pytest.mark.asyncio
    async def test_marks_job_submitted(self, mock_deps, manager):
        from melting.core.application_manager import _handle_form_submitted

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=MagicMock(
            status="saved", application_state="draft",
        ))
        mock_deps["jt_dao"].mark_application_submitted = AsyncMock()

        result = await _handle_form_submitted("user-1", {"job_id": "job-1"})

        mock_deps["jt_dao"].mark_application_submitted.assert_called_once()
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_correlation_response(self, mock_deps, manager):
        from melting.core.application_manager import _handle_form_submitted

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=MagicMock(
            status="saved", application_state="draft",
        ))
        mock_deps["jt_dao"].mark_application_submitted = AsyncMock()

        result = await _handle_form_submitted("user-1", {
            "job_id": "job-1",
            "correlation_id": "corr-1",
        })

        assert result["type"] == "form_submitted_result"
        assert result["correlation_id"] == "corr-1"
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_no_job_id_does_nothing(self, mock_deps, manager):
        from melting.core.application_manager import _handle_form_submitted

        result = await _handle_form_submitted("user-1", {})

        mock_deps["jt_dao"].mark_application_submitted.assert_not_called()
        assert result is None


class TestGetExtensionStatus:

    @pytest.mark.asyncio
    async def test_connected(self, mock_deps, manager):
        mock_deps["ext"].is_connected.return_value = True

        result = await manager.get_extension_status("user-1")

        assert result["connected"] is True

    @pytest.mark.asyncio
    async def test_disconnected(self, mock_deps, manager):
        mock_deps["ext"].is_connected.return_value = False

        result = await manager.get_extension_status("user-1")

        assert result["connected"] is False
        assert "error" in result


class TestExtractFormStructure:

    @pytest.mark.asyncio
    async def test_happy_path(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "found": True,
            "navigated": True,
            "tab_id": 42,
            "final_url": "https://example.com/apply",
            "inputs": [{"selector": "#name", "label": "Name", "type": "text"}],
            "submit_button": {"selector": "#submit", "text": "Submit"},
        })

        result = await manager.extract_form_structure("user-1", "job-1")

        assert result["found"] is True
        assert result["tab_id"] == 42
        assert len(result["inputs"]) == 1

    @pytest.mark.asyncio
    async def test_job_not_found(self, mock_deps, manager):
        from melting.core.exceptions import ResourceNotFoundException
        mock_deps["companies"].get_job = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException):
            await manager.extract_form_structure("user-1", "job-1")

    @pytest.mark.asyncio
    async def test_job_not_tracked(self, mock_deps, manager, mock_job):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=None)

        from melting.core.exceptions import ValidationException
        with pytest.raises(ValidationException, match="not tracked"):
            await manager.extract_form_structure("user-1", "job-1")

    @pytest.mark.asyncio
    async def test_no_application_url(self, mock_deps, manager, mock_tracking):
        job = MagicMock()
        job.application_url = None
        mock_deps["companies"].get_job = AsyncMock(return_value=job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)

        from melting.core.exceptions import ValidationException
        with pytest.raises(ValidationException, match="no application URL"):
            await manager.extract_form_structure("user-1", "job-1")

    @pytest.mark.asyncio
    async def test_extension_disconnected(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = False

        from melting.core.exceptions import ValidationException
        with pytest.raises(ValidationException, match="not connected"):
            await manager.extract_form_structure("user-1", "job-1")

    @pytest.mark.asyncio
    async def test_url_override(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "found": True,
            "navigated": False,
            "tab_id": 42,
            "final_url": "https://override.com/apply",
            "inputs": [],
            "submit_button": None,
        })
        mock_deps["jt_dao"].update_application_state = AsyncMock()
        mock_deps["companies"].update_job = AsyncMock()

        result = await manager.extract_form_structure(
            "user-1", "job-1", url_override="https://override.com/apply",
        )

        assert result["found"] is True
        mock_deps["companies"].update_job.assert_called_once()


class TestGetDraftForUrl:

    @pytest.mark.asyncio
    async def test_returns_draft(self, mock_deps, manager):
        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(return_value={
            "job_id": "job-1",
            "job_title": "Engineer",
            "company_name": "Acme",
            "application_draft": {"fields": [{"selector": "#name", "value": "John", "label": "Name"}]},
        })
        mock_deps["users"].get_resume = AsyncMock(return_value=None)

        result = await manager.get_draft_for_url("user-1", "https://example.com/apply")

        assert result["job_id"] == "job-1"
        assert len(result["fields"]) == 1

    @pytest.mark.asyncio
    async def test_returns_none_when_no_draft(self, mock_deps, manager):
        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(return_value=None)

        result = await manager.get_draft_for_url("user-1", "https://example.com/apply")

        assert result is None
