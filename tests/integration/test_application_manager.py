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
        patch(f"{MODULE}.event_bus") as mock_event_bus,
    ):
        mock_event_bus.emit = AsyncMock()
        yield {
            "ext": mock_ext,
            "companies": mock_companies,
            "jt_dao": mock_jt_dao,
            "users": mock_users,
            "gcs": mock_gcs,
            "cl": mock_cl,
            "resume": mock_resume,
            "jtm": mock_jtm,
            "event_bus": mock_event_bus,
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
        # application_url is NOT mutated — form_url stored on tracking state instead
        mock_deps["companies"].update_job.assert_not_called()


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

    @pytest.mark.asyncio
    async def test_returns_none_when_draft_has_no_fields(self, mock_deps, manager):
        """Draft with only documents (cover letter/resume) but no form fields should return None."""
        mock_deps["jt_dao"].get_draft_by_form_url = AsyncMock(return_value={
            "job_id": "job-1",
            "job_title": "Engineer",
            "company_name": "Acme",
            "application_draft": {"documents": {"cover_letter": {"text": "Dear..."}}},
        })

        result = await manager.get_draft_for_url("user-1", "https://example.com/apply")

        assert result is None


class TestExtractFormStructureExceptions:
    """Timeout/cancel should raise ValidationException, not return error dicts."""

    @pytest.mark.asyncio
    async def test_timeout_raises_validation_exception(self, mock_deps, manager, mock_job, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError)

        with pytest.raises(ValidationException, match="timed out"):
            await manager.extract_form_structure("user-1", "job-1")

    @pytest.mark.asyncio
    async def test_cancelled_raises_validation_exception(self, mock_deps, manager, mock_job, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.CancelledError)

        with pytest.raises(ValidationException, match="cancelled"):
            await manager.extract_form_structure("user-1", "job-1")


class TestFillFormFields:

    @pytest.mark.asyncio
    async def test_success(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": True,
            "results": [{"selector": "#name", "success": True}],
        })
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value=None)
        mock_deps["jt_dao"].save_application_draft = AsyncMock()

        fields = [{"selector": "#name", "value": "John", "label": "Name"}]
        result = await manager.fill_form_fields("user-1", "job-1", 42, fields)

        assert result["success"] is True
        assert result["draft_saved"] is True

    @pytest.mark.asyncio
    async def test_with_resume(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["resume"].get_resume_pdf_url = AsyncMock(return_value={
            "url": "https://gcs.example.com/resume.pdf",
            "filename": "resume.pdf",
        })
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": True,
            "results": [{"selector": "#resume", "success": True}],
        })
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value=None)
        mock_deps["jt_dao"].save_application_draft = AsyncMock()

        fields = [{"selector": "#resume", "file_key": "resume", "label": "Resume"}]
        result = await manager.fill_form_fields("user-1", "job-1", 42, fields)

        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_with_cover_letter(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["cl"].get_cover_letter_pdf_url = AsyncMock(return_value={
            "url": "https://gcs.example.com/cover_letter.pdf",
            "filename": "cover_letter.pdf",
        })
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": True,
            "results": [{"selector": "#cl", "success": True}],
        })
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value=None)
        mock_deps["jt_dao"].save_application_draft = AsyncMock()

        fields = [{"selector": "#cl", "file_key": "cover_letter", "label": "Cover Letter"}]
        result = await manager.fill_form_fields("user-1", "job-1", 42, fields)

        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_timeout_raises_validation_exception(self, mock_deps, manager, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError)

        with pytest.raises(ValidationException, match="timed out"):
            await manager.fill_form_fields("user-1", "job-1", 42, [])

    @pytest.mark.asyncio
    async def test_cancelled_raises_validation_exception(self, mock_deps, manager, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.CancelledError)

        with pytest.raises(ValidationException, match="cancelled"):
            await manager.fill_form_fields("user-1", "job-1", 42, [])

    @pytest.mark.asyncio
    async def test_draft_saving_merges_fields(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": True,
            "results": [],
        })
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value={
            "fields": [{"selector": "#old", "value": "old", "label": "Old"}],
        })
        mock_deps["jt_dao"].save_application_draft = AsyncMock()

        new_fields = [{"selector": "#new", "value": "new", "label": "New"}]
        await manager.fill_form_fields("user-1", "job-1", 42, new_fields)

        saved_draft = mock_deps["jt_dao"].save_application_draft.call_args[0][2]
        assert len(saved_draft["fields"]) == 2


class TestSubmitApplication:

    @pytest.mark.asyncio
    async def test_success(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": True,
            "confirmation_url": "https://example.com/thanks",
        })
        mock_deps["jtm"].update_tracking = AsyncMock()

        result = await manager.submit_application("user-1", "job-1", 42)

        assert result["success"] is True
        assert result["confirmation_url"] == "https://example.com/thanks"
        mock_deps["jtm"].update_tracking.assert_called_once()

    @pytest.mark.asyncio
    async def test_already_applied(self, mock_deps, manager):
        from melting.core.exceptions import ValidationException

        tracking = MagicMock(status="applied", application_state="submitted")
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=tracking)

        with pytest.raises(ValidationException, match="Already applied"):
            await manager.submit_application("user-1", "job-1", 42)

    @pytest.mark.asyncio
    async def test_timeout_raises_validation_exception(self, mock_deps, manager, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError)

        with pytest.raises(ValidationException, match="timed out"):
            await manager.submit_application("user-1", "job-1", 42)

    @pytest.mark.asyncio
    async def test_cancelled_raises_validation_exception(self, mock_deps, manager, mock_tracking):
        from melting.core.exceptions import ValidationException

        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=asyncio.CancelledError)

        with pytest.raises(ValidationException, match="cancelled"):
            await manager.submit_application("user-1", "job-1", 42)

    @pytest.mark.asyncio
    async def test_failure_marks_failed(self, mock_deps, manager, mock_tracking):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "success": False,
            "error": "Submit button not found",
        })
        mock_deps["jt_dao"].mark_application_failed = AsyncMock()

        result = await manager.submit_application("user-1", "job-1", 42)

        assert result["success"] is False
        mock_deps["jt_dao"].mark_application_failed.assert_called_once()


class TestOpenAndFillDraft:

    @pytest.mark.asyncio
    async def test_happy_path(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True

        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=[
            {
                "found": True, "navigated": True, "tab_id": 42,
                "final_url": "https://example.com/apply",
                "inputs": [{"selector": "#name", "label": "Name", "type": "text"}],
                "submit_button": {"selector": "#submit", "text": "Submit"},
            },
            {
                "success": True,
                "results": [{"selector": "#name", "success": True}],
            },
        ])
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value={
            "fields": [{"selector": "#old", "value": "John", "label": "Name"}],
        })
        mock_deps["users"].get_resume = AsyncMock(return_value=None)
        company = MagicMock()
        company.name = "Acme"
        mock_deps["companies"].get_by_id = AsyncMock(return_value=company)

        result = await manager.open_and_fill_draft("user-1", "job-1")

        assert result["success"] is True
        assert result["fields_matched"] == 1

    @pytest.mark.asyncio
    async def test_no_draft(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "found": True, "navigated": True, "tab_id": 42,
            "final_url": "https://example.com/apply",
            "inputs": [{"selector": "#name", "label": "Name", "type": "text"}],
            "submit_button": None,
        })
        mock_deps["jt_dao"].get_application_draft = AsyncMock(return_value=None)

        result = await manager.open_and_fill_draft("user-1", "job-1")

        assert result["success"] is False
        assert "No saved draft" in result["error"]

    @pytest.mark.asyncio
    async def test_form_not_found(self, mock_deps, manager, mock_job, mock_tracking):
        mock_deps["companies"].get_job = AsyncMock(return_value=mock_job)
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=mock_tracking)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "found": False,
            "error": "No form found",
            "final_url": "https://example.com/apply",
        })

        result = await manager.open_and_fill_draft("user-1", "job-1")

        assert result["success"] is False


class TestMatchFieldsByLabel:

    def test_exact_match(self, manager):
        draft = [{"selector": "#old", "value": "John", "label": "First Name"}]
        form = [{"selector": "#new", "label": "First Name", "type": "text"}]

        result = manager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new"
        assert result[0]["value"] == "John"

    def test_normalized_match(self, manager):
        draft = [{"selector": "#old", "value": "John", "label": "First Name *"}]
        form = [{"selector": "#new", "label": "first name", "type": "text"}]

        result = manager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new"

    def test_fuzzy_match(self, manager):
        draft = [{"selector": "#old", "value": "John", "label": "Your First Name"}]
        form = [{"selector": "#new", "label": "Your First Names", "type": "text"}]

        result = manager._match_fields_by_label(draft, form)

        assert len(result) == 1

    def test_file_fallback(self, manager):
        draft = [{"selector": "#old", "file_key": "resume"}]
        form = [{"selector": "#new_file", "label": "Resume Upload", "type": "file"}]

        result = manager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new_file"
        assert result[0]["file_key"] == "resume"


class TestNormalizeLabel:

    def test_basic(self, manager):
        assert manager._normalize_label("First Name *") == "first name"

    def test_collapses_whitespace(self, manager):
        assert manager._normalize_label("  First   Name  ") == "first name"

    def test_removes_markers(self, manager):
        assert manager._normalize_label("Email:*?") == "email"


class TestMergeFields:

    def test_new_overwrites_existing(self, manager):
        existing = [{"selector": "#a", "value": "old", "label": "Name"}]
        new = [{"selector": "#b", "value": "new", "label": "Name"}]

        result = manager._merge_fields(existing, new)

        assert len(result) == 1
        assert result[0]["value"] == "new"

    def test_preserves_different_labels(self, manager):
        existing = [{"selector": "#a", "value": "old", "label": "First"}]
        new = [{"selector": "#b", "value": "new", "label": "Last"}]

        result = manager._merge_fields(existing, new)

        assert len(result) == 2


class TestMarkSubmittedFromExtension:

    @pytest.mark.asyncio
    async def test_marks_submitted(self, mock_deps, manager):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=MagicMock(
            status="saved", application_state="draft",
        ))
        mock_deps["jt_dao"].mark_application_submitted = AsyncMock()

        await manager.mark_submitted_from_extension("user-1", "job-1")

        mock_deps["jt_dao"].mark_application_submitted.assert_called_once()

    @pytest.mark.asyncio
    async def test_ignores_untracked(self, mock_deps, manager):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=None)

        await manager.mark_submitted_from_extension("user-1", "job-1")

        mock_deps["jt_dao"].mark_application_submitted.assert_not_called()

    @pytest.mark.asyncio
    async def test_ignores_already_applied(self, mock_deps, manager):
        mock_deps["jt_dao"].get_tracked_job = AsyncMock(return_value=MagicMock(
            status="applied", application_state="submitted",
        ))

        await manager.mark_submitted_from_extension("user-1", "job-1")

        mock_deps["jt_dao"].mark_application_submitted.assert_not_called()
