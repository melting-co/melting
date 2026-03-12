"""
Tests for AutoApplyManager

Tests form extraction orchestration with mocked extension connection.
Uses mocks for extension_manager, companies_dao, and job_tracking_dao
since we can't have a real browser extension in tests.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.auto_apply_manager import AutoApplyManager
from melting.core.exceptions import ResourceNotFoundException, ValidationException

@pytest.fixture
def auto_apply_manager():
    """Fresh AutoApplyManager instance for each test."""
    return AutoApplyManager()


@pytest.fixture
def mock_job():
    """Mock job with application URL."""
    job = MagicMock()
    job.id = "job-123"
    job.application_url = "https://example.com/jobs/123/apply"
    return job


@pytest.fixture
def mock_tracking():
    """Mock job tracking record."""
    tracking = MagicMock()
    tracking.job_id = "job-123"
    tracking.user_id = "user-123"
    tracking.application_state = None
    return tracking


class TestGetExtensionStatus:
    """Tests for checking extension connection status."""

    @pytest.mark.asyncio
    async def test_extension_connected(self, auto_apply_manager):
        """Returns connected=True when extension is connected."""
        with patch("melting.core.auto_apply_manager.extension_manager") as mock_ext:
            mock_ext.is_connected.return_value = True

            result = await auto_apply_manager.get_extension_status("user-123")

            assert result["connected"] is True
            assert "error" not in result
            mock_ext.is_connected.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, auto_apply_manager):
        """Returns connected=False with error message when extension not connected."""
        with patch("melting.core.auto_apply_manager.extension_manager") as mock_ext:
            mock_ext.is_connected.return_value = False

            result = await auto_apply_manager.get_extension_status("user-123")

            assert result["connected"] is False
            assert "error" in result
            assert "Extension not connected" in result["error"]


class TestExtractFormStructure:
    """Tests for form extraction orchestration."""

    @pytest.mark.asyncio
    async def test_job_not_found(self, auto_apply_manager):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with patch("melting.core.auto_apply_manager.companies_dao") as mock_dao:
            mock_dao.get_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await auto_apply_manager.extract_form_structure("user-123", "bad-job-id")

            assert "Job not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_job_no_application_url(self, auto_apply_manager):
        """Raises ValidationException when job has no application URL."""
        mock_job = MagicMock()
        mock_job.application_url = None

        with patch("melting.core.auto_apply_manager.companies_dao") as mock_dao:
            mock_dao.get_job = AsyncMock(return_value=mock_job)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert "no application URL" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_job_not_tracked(self, auto_apply_manager, mock_job):
        """Raises ValidationException when user isn't tracking the job."""
        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert "not tracked" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, auto_apply_manager, mock_job, mock_tracking):
        """Raises ValidationException when extension is not connected."""
        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = False

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert "Extension not connected" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_successful_extraction(self, auto_apply_manager, mock_job, mock_tracking):
        """Returns form structure on successful extraction."""
        extension_response = {
            "found": True,
            "navigated": False,
            "initial_url": mock_job.application_url,
            "final_url": mock_job.application_url,
            "tab_id": 42,
            "inputs": [
                {"selector": "#name", "name": "name", "type": "text", "required": True, "label": "Full Name*", "context": "Full Name*"},
                {"selector": "#email", "name": "email", "type": "email", "required": True, "label": "Email*", "context": "Email*"},
            ],
            "submit_button": {"id": "submit", "text": "Submit Application", "selector": "#submit"},
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert result["found"] is True
            assert result["navigated"] is False
            assert len(result["inputs"]) == 2
            assert result["submit_button"]["text"] == "Submit Application"
            assert result["tab_id"] == 42

    @pytest.mark.asyncio
    async def test_extraction_with_navigation(self, auto_apply_manager, mock_job, mock_tracking):
        """Persists form_url when extension navigates to different URL."""
        final_url = "https://boards.greenhouse.io/company/jobs/456"
        extension_response = {
            "found": True,
            "navigated": True,
            "initial_url": mock_job.application_url,
            "final_url": final_url,
            "tab_id": 42,
            "inputs": [{"selector": "#name", "type": "text", "required": True, "label": "Name*", "context": "Name*"}],
            "submit_button": {"text": "Submit"},
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.update_job = AsyncMock()
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.update_application_state = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert result["found"] is True
            assert result["navigated"] is True
            assert result["final_url"] == final_url

            mock_tracking_dao.update_application_state.assert_called_once()
            call_kwargs = mock_tracking_dao.update_application_state.call_args.kwargs
            assert call_kwargs["form_url"] == final_url

    @pytest.mark.asyncio
    async def test_url_override(self, auto_apply_manager, mock_job, mock_tracking):
        """Uses url_override instead of stored application_url when provided."""
        override_url = "https://jobs.ashbyhq.com/company/abc123/application"
        extension_response = {
            "found": True,
            "navigated": False,
            "initial_url": override_url,
            "final_url": override_url,
            "tab_id": 42,
            "inputs": [{"selector": "#name", "type": "text", "label": "Name*", "context": "Name*"}],
            "submit_button": {"text": "Submit"},
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.update_job = AsyncMock()
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.update_application_state = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.extract_form_structure(
                "user-123", "job-123", url_override=override_url
            )

            assert result["found"] is True
            assert result["tab_id"] == 42

            # Verify the command sent to extension uses the override URL
            sent_command = mock_ext.send_message_and_wait.call_args.args[1]
            assert sent_command["url"] == override_url

            # Since override_url != job.application_url, URL should be persisted
            mock_companies.update_job.assert_called_once_with(
                "job-123", {"application_url": override_url}
            )

    @pytest.mark.asyncio
    async def test_url_override_bypasses_missing_stored_url(self, auto_apply_manager, mock_tracking):
        """url_override works even when stored application_url is None."""
        mock_job = MagicMock()
        mock_job.application_url = None

        override_url = "https://jobs.ashbyhq.com/company/abc123/application"
        extension_response = {
            "found": True,
            "navigated": False,
            "initial_url": override_url,
            "final_url": override_url,
            "tab_id": 42,
            "inputs": [{"selector": "#name", "type": "text", "label": "Name*", "context": "Name*"}],
            "submit_button": {"text": "Submit"},
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.update_job = AsyncMock()
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.update_application_state = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.extract_form_structure(
                "user-123", "job-123", url_override=override_url
            )

            assert result["found"] is True

            # Verify URL was persisted (override_url != None)
            mock_companies.update_job.assert_called_once_with(
                "job-123", {"application_url": override_url}
            )

    @pytest.mark.asyncio
    async def test_extraction_form_not_found(self, auto_apply_manager, mock_job, mock_tracking):
        """Returns error dict when extension doesn't find a form."""
        extension_response = {
            "found": False,
            "error": "No form or Apply button found",
            "initial_url": mock_job.application_url,
            "final_url": mock_job.application_url,
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.extract_form_structure("user-123", "job-123")

            assert result["found"] is False
            assert "No form or Apply button found" in result["error"]

    @pytest.mark.asyncio
    async def test_extraction_timeout(self, auto_apply_manager, mock_job, mock_tracking):
        """Returns timeout error when extension doesn't respond."""
        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError())

            result = await auto_apply_manager.extract_form_structure(
                "user-123", "job-123", timeout_seconds=0.1
            )

            assert result["found"] is False
            assert "timed out" in result["error"]


class TestFillFormFields:
    """Tests for form filling orchestration."""

    @pytest.mark.asyncio
    async def test_job_not_tracked(self, auto_apply_manager):
        """Raises ValidationException when user isn't tracking the job."""
        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.fill_form_fields(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                    fields=[{"selector": "#name", "value": "John"}],
                )

            assert "not tracked" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, auto_apply_manager, mock_tracking):
        """Raises ValidationException when extension is not connected."""
        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = False

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.fill_form_fields(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                    fields=[{"selector": "#name", "value": "John"}],
                )

            assert "Extension not connected" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_successful_fill(self, auto_apply_manager, mock_tracking):
        """Returns success with per-field results on successful fill."""
        extension_response = {
            "success": True,
            "results": [
                {"selector": "#name", "success": True},
                {"selector": "#email", "success": True},
            ],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[
                    {"selector": "#name", "value": "John"},
                    {"selector": "#email", "value": "john@example.com"},
                ],
            )

            assert result["success"] is True
            assert len(result["results"]) == 2
            assert all(r["success"] for r in result["results"])

            # Verify draft was saved
            mock_tracking_dao.save_application_draft.assert_called_once()

    @pytest.mark.asyncio
    async def test_fill_with_resume(self, auto_apply_manager, mock_tracking):
        """Resolves resume file_key to signed GCS URL."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#resume", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.users_dao") as mock_users_dao,
            patch("melting.core.auto_apply_manager.gcs_client") as mock_gcs,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
            patch("melting.core.auto_apply_manager.resume_generator_manager") as mock_resume_gen,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_resume_gen.get_resume_pdf_url = AsyncMock(side_effect=ValidationException("No tailored resume"))
            mock_users_dao.get_resume = AsyncMock(return_value={
                "gcs_key": "users/user-123/resume_abc123.pdf",
                "file_name": "John_Doe_Resume.pdf",
            })
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed-url")
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#resume", "file_key": "resume"}],
            )

            assert result["success"] is True

            # Verify the command sent to extension has the resolved URL
            sent_command = mock_ext.send_message_and_wait.call_args.args[1]
            assert sent_command["fields"][0]["file_url"] == "https://storage.googleapis.com/signed-url"
            assert sent_command["fields"][0]["file_name"] == "John_Doe_Resume.pdf"

    @pytest.mark.asyncio
    async def test_fill_with_tailored_resume(self, auto_apply_manager, mock_tracking):
        """Uses tailored resume URL when available instead of static resume."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#resume", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
            patch("melting.core.auto_apply_manager.resume_generator_manager") as mock_resume_gen,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_resume_gen.get_resume_pdf_url = AsyncMock(return_value={
                "url": "https://storage.googleapis.com/tailored-resume-signed",
                "filename": "Resume_TechCo.pdf",
            })
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#resume", "file_key": "resume"}],
            )

            assert result["success"] is True

            # Verify the tailored resume URL was used
            sent_command = mock_ext.send_message_and_wait.call_args.args[1]
            assert sent_command["fields"][0]["file_url"] == "https://storage.googleapis.com/tailored-resume-signed"
            assert sent_command["fields"][0]["file_name"] == "Resume_TechCo.pdf"

    @pytest.mark.asyncio
    async def test_fill_with_no_resume(self, auto_apply_manager, mock_tracking):
        """Handles missing resume gracefully."""
        extension_response = {
            "success": False,
            "results": [{"selector": "#resume", "success": False, "error": "No resume uploaded"}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.users_dao") as mock_users_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
            patch("melting.core.auto_apply_manager.resume_generator_manager") as mock_resume_gen,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_resume_gen.get_resume_pdf_url = AsyncMock(side_effect=ValidationException("No tailored resume"))
            mock_users_dao.get_resume = AsyncMock(return_value=None)  # No resume
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#resume", "file_key": "resume"}],
            )

            # The fill should complete but report the field as failed
            assert result["success"] is False

    @pytest.mark.asyncio
    async def test_fill_timeout(self, auto_apply_manager, mock_tracking):
        """Returns timeout error when extension doesn't respond."""
        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError())

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#name", "value": "John"}],
                timeout_seconds=0.1,
            )

            assert result["success"] is False
            assert "timed out" in result["error"]

    @pytest.mark.asyncio
    async def test_successful_fill_returns_draft_saved_true(self, auto_apply_manager, mock_tracking):
        """Returns draft_saved=True when fill succeeds and draft is saved."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#name", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#name", "value": "John"}],
            )

            assert result["success"] is True
            assert result["draft_saved"] is True
            mock_tracking_dao.save_application_draft.assert_called_once()

    @pytest.mark.asyncio
    async def test_failed_fill_returns_draft_saved_false(self, auto_apply_manager, mock_tracking):
        """Returns draft_saved=False when fill fails - draft is NOT saved."""
        extension_response = {
            "success": False,
            "results": [{"selector": "#name", "success": False, "error": "Field not found"}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#name", "value": "John"}],
            )

            assert result["success"] is False
            assert result["draft_saved"] is False
            # Draft should NOT be saved on failure
            mock_tracking_dao.save_application_draft.assert_not_called()

    @pytest.mark.asyncio
    async def test_fill_merges_with_existing_draft(self, auto_apply_manager, mock_tracking):
        """Multiple fill calls merge fields instead of replacing entire draft."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#phone", "success": True}],
        }

        existing_draft = {
            "fields": [
                {"selector": "#name", "label": "Full Name", "value": "John Doe"},
                {"selector": "#email", "label": "Email", "value": "john@example.com"},
            ],
            "filled_at": "2026-02-01T10:00:00",
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            # Fill a new field (phone)
            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#phone", "label": "Phone", "value": "555-1234"}],
            )

            assert result["success"] is True
            assert result["draft_saved"] is True

            # Verify the saved draft contains all 3 fields (2 existing + 1 new)
            save_call = mock_tracking_dao.save_application_draft.call_args
            saved_draft = save_call.args[2]  # draft_data is 3rd positional arg
            saved_fields = saved_draft["fields"]

            # Should have 3 fields total
            assert len(saved_fields) == 3
            labels = {f.get("label") for f in saved_fields}
            assert labels == {"Full Name", "Email", "Phone"}

    @pytest.mark.asyncio
    async def test_fill_updates_existing_field_by_label(self, auto_apply_manager, mock_tracking):
        """Filling a field with same label updates the existing field."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#name", "success": True}],
        }

        existing_draft = {
            "fields": [
                {"selector": "#name", "label": "Full Name", "value": "John Doe"},
                {"selector": "#email", "label": "Email", "value": "john@example.com"},
            ],
            "filled_at": "2026-02-01T10:00:00",
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            # Fill the same field with updated value
            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#name", "label": "Full Name", "value": "Jane Smith"}],
            )

            assert result["success"] is True
            assert result["draft_saved"] is True

            # Verify the saved draft has 2 fields with updated name
            save_call = mock_tracking_dao.save_application_draft.call_args
            saved_draft = save_call.args[2]
            saved_fields = saved_draft["fields"]

            assert len(saved_fields) == 2
            name_field = next(f for f in saved_fields if f.get("label") == "Full Name")
            assert name_field["value"] == "Jane Smith"

    @pytest.mark.asyncio
    async def test_fill_with_no_existing_draft(self, auto_apply_manager, mock_tracking):
        """First fill creates new draft when no existing draft."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#name", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#name", "label": "Full Name", "value": "John Doe"}],
            )

            assert result["success"] is True
            assert result["draft_saved"] is True

            # Verify draft was saved with just the new field
            save_call = mock_tracking_dao.save_application_draft.call_args
            saved_draft = save_call.args[2]
            saved_fields = saved_draft["fields"]

            assert len(saved_fields) == 1
            assert saved_fields[0]["label"] == "Full Name"
            assert saved_fields[0]["value"] == "John Doe"

    @pytest.mark.asyncio
    async def test_fill_with_cover_letter(self, auto_apply_manager, mock_tracking):
        """Resolves cover letter file_key to signed GCS URL."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#cover_letter", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.cover_letter_manager") as mock_cl_mgr,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_cl_mgr.get_cover_letter_pdf_url = AsyncMock(return_value={
                "url": "https://storage.googleapis.com/cover-letter-signed",
                "filename": "Cover_Letter_TechCo.pdf",
            })
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#cover_letter", "file_key": "cover_letter"}],
            )

            assert result["success"] is True
            sent_command = mock_ext.send_message_and_wait.call_args[0][1]
            assert sent_command["fields"][0]["file_url"] == "https://storage.googleapis.com/cover-letter-signed"
            assert sent_command["fields"][0]["file_name"] == "Cover_Letter_TechCo.pdf"

    @pytest.mark.asyncio
    async def test_resume_still_works_after_cover_letter_support(self, auto_apply_manager, mock_tracking):
        """Regression: file_key='resume' still resolves correctly."""
        extension_response = {
            "success": True,
            "results": [{"selector": "#resume", "success": True}],
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.users_dao") as mock_users_dao,
            patch("melting.core.auto_apply_manager.gcs_client") as mock_gcs,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
            patch("melting.core.auto_apply_manager.resume_generator_manager") as mock_resume_gen,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_resume_gen.get_resume_pdf_url = AsyncMock(side_effect=ValidationException("No tailored resume"))
            mock_users_dao.get_resume = AsyncMock(return_value={
                "gcs_key": "users/user-123/resume.pdf",
                "file_name": "Resume.pdf",
            })
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/resume-signed")
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.fill_form_fields(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                fields=[{"selector": "#resume", "file_key": "resume"}],
            )

            assert result["success"] is True
            sent_command = mock_ext.send_message_and_wait.call_args[0][1]
            assert sent_command["fields"][0]["file_url"] == "https://storage.googleapis.com/resume-signed"


class TestGetDraftForUrl:
    """Tests for draft URL lookup."""

    @pytest.mark.asyncio
    async def test_returns_draft_when_found(self, auto_apply_manager):
        """Returns formatted draft data when found."""
        mock_draft = {
            "job_id": "job-123",
            "job_title": "Software Engineer",
            "company_name": "Acme Corp",
            "application_draft": {
                "fields": [
                    {"selector": "#name", "value": "John"},
                    {"selector": "#email", "value": "john@example.com"},
                ],
                "filled_at": "2026-02-01T10:00:00",
            },
        }

        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_draft_by_form_url = AsyncMock(return_value=mock_draft)

            result = await auto_apply_manager.get_draft_for_url(
                user_id="user-123",
                url="https://boards.greenhouse.io/company/jobs/123",
            )

            assert result is not None
            assert result["job_id"] == "job-123"
            assert result["job_title"] == "Software Engineer"
            assert result["company_name"] == "Acme Corp"
            assert len(result["fields"]) == 2
            mock_dao.get_draft_by_form_url.assert_called_once_with(
                "user-123", "https://boards.greenhouse.io/company/jobs/123"
            )

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self, auto_apply_manager):
        """Returns None when no draft exists for URL."""
        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_draft_by_form_url = AsyncMock(return_value=None)

            result = await auto_apply_manager.get_draft_for_url(
                user_id="user-123",
                url="https://nonexistent.com/form",
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_resolves_resume_file_key_to_signed_url(self, auto_apply_manager):
        """Resolves file_key references to signed URLs when returning draft."""
        mock_draft = {
            "job_id": "job-123",
            "job_title": "Software Engineer",
            "company_name": "Acme Corp",
            "application_draft": {
                "fields": [
                    {"selector": "#name", "value": "John"},
                    {"selector": "#resume", "file_key": "resume"},
                ],
                "filled_at": "2026-02-01T10:00:00",
            },
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.auto_apply_manager.users_dao") as mock_users_dao,
            patch("melting.core.auto_apply_manager.gcs_client") as mock_gcs,
            patch("melting.core.auto_apply_manager.resume_generator_manager") as mock_resume_gen,
        ):
            mock_dao.get_draft_by_form_url = AsyncMock(return_value=mock_draft)
            mock_resume_gen.get_resume_pdf_url = AsyncMock(side_effect=ValidationException("No tailored resume"))
            mock_users_dao.get_resume = AsyncMock(return_value={
                "gcs_key": "users/user-123/resume.pdf",
                "file_name": "John_Resume.pdf",
            })
            mock_gcs.get_signed_url = AsyncMock(
                return_value="https://storage.googleapis.com/signed-url"
            )

            result = await auto_apply_manager.get_draft_for_url(
                user_id="user-123",
                url="https://boards.greenhouse.io/company/jobs/123",
            )

            assert result is not None
            assert len(result["fields"]) == 2

            # Find the resume field and verify it has signed URL
            resume_field = next(f for f in result["fields"] if f.get("selector") == "#resume")
            assert resume_field["file_url"] == "https://storage.googleapis.com/signed-url"
            assert resume_field["file_name"] == "John_Resume.pdf"
            assert "file_key" not in resume_field  # file_key should be replaced


class TestSubmitApplication:
    """Tests for application submission orchestration."""

    @pytest.mark.asyncio
    async def test_job_not_tracked(self, auto_apply_manager):
        """Raises ValidationException when user isn't tracking the job."""
        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.submit_application(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                )

            assert "not tracked" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_already_applied_by_status(self, auto_apply_manager):
        """Raises ValidationException when job status is 'applied'."""
        mock_tracking = MagicMock()
        mock_tracking.status = "applied"
        mock_tracking.application_state = "draft"

        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.submit_application(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                )

            assert "Already applied" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_already_applied_by_application_state(self, auto_apply_manager):
        """Raises ValidationException when application_state is 'submitted'."""
        mock_tracking = MagicMock()
        mock_tracking.status = "saved"
        mock_tracking.application_state = "submitted"

        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.submit_application(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                )

            assert "Already applied" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, auto_apply_manager, mock_tracking):
        """Raises ValidationException when extension is not connected."""
        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = False

            with pytest.raises(ValidationException) as exc_info:
                await auto_apply_manager.submit_application(
                    user_id="user-123",
                    job_id="job-123",
                    tab_id=42,
                )

            assert "Extension not connected" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_successful_submission(self, auto_apply_manager, mock_tracking):
        """Marks application as submitted on success via update_tracking."""
        extension_response = {
            "success": True,
            "confirmation_url": "https://example.com/thank-you",
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.job_tracking_manager") as mock_tracking_mgr,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_mgr.update_tracking = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.submit_application(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
            )

            assert result["success"] is True
            assert result["confirmation_url"] == "https://example.com/thank-you"

            mock_tracking_mgr.update_tracking.assert_called_once_with(
                user_id="user-123",
                job_id="job-123",
                status="applied",
            )

    @pytest.mark.asyncio
    async def test_submission_failure(self, auto_apply_manager, mock_tracking):
        """Marks application as failed and preserves draft on failure."""
        extension_response = {
            "success": False,
            "error": "Validation error: Phone number is required",
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.mark_application_failed = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            result = await auto_apply_manager.submit_application(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
            )

            assert result["success"] is False
            assert "Phone number is required" in result["error"]

            # Verify mark_application_failed was called
            mock_tracking_dao.mark_application_failed.assert_called_once_with(
                job_id="job-123",
                user_id="user-123",
                error="Validation error: Phone number is required",
            )

    @pytest.mark.asyncio
    async def test_submission_timeout(self, auto_apply_manager, mock_tracking):
        """Returns timeout error without marking failed (user should check manually)."""
        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.job_tracking_manager") as mock_tracking_mgr,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_mgr.update_tracking = AsyncMock()
            mock_tracking_dao.mark_application_failed = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(side_effect=asyncio.TimeoutError())

            result = await auto_apply_manager.submit_application(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
                timeout_seconds=0.1,
            )

            assert result["success"] is False
            assert "timed out" in result["error"]

            mock_tracking_mgr.update_tracking.assert_not_called()
            mock_tracking_dao.mark_application_failed.assert_not_called()

    @pytest.mark.asyncio
    async def test_sends_correct_command(self, auto_apply_manager, mock_tracking):
        """Sends submit_form command with correct parameters."""
        extension_response = {
            "success": True,
            "confirmation_url": "https://example.com/thank-you",
        }

        with (
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.job_tracking_manager") as mock_tracking_mgr,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_mgr.update_tracking = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extension_response)

            await auto_apply_manager.submit_application(
                user_id="user-123",
                job_id="job-123",
                tab_id=42,
            )

            sent_command = mock_ext.send_message_and_wait.call_args.args[1]
            assert sent_command["type"] == "submit_form"
            assert sent_command["tab_id"] == 42
            assert "correlation_id" in sent_command


class TestMatchFieldsByLabel:
    """Tests for label-based field matching."""

    def test_exact_label_match(self):
        """Matches fields by exact label."""
        draft = [
            {"selector": "#old-name", "label": "Full Name", "value": "John Doe"},
            {"selector": "#old-email", "label": "Email", "value": "john@example.com"},
        ]
        form = [
            {"selector": "#new-name", "label": "Full Name", "type": "text"},
            {"selector": "#new-email", "label": "Email", "type": "email"},
        ]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 2
        assert result[0]["selector"] == "#new-name"
        assert result[0]["value"] == "John Doe"
        assert result[1]["selector"] == "#new-email"
        assert result[1]["value"] == "john@example.com"

    def test_normalized_label_match(self):
        """Matches labels after normalization (case, whitespace, markers)."""
        draft = [{"selector": "#old", "label": "Full Name*", "value": "John"}]
        form = [{"selector": "#new", "label": "  full name  ", "type": "text"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new"

    def test_file_fallback_by_type_uniqueness(self):
        """Falls back to type matching for file inputs when only one exists."""
        draft = [{"selector": "#old-resume", "file_key": "resume"}]
        form = [
            {"selector": "#name", "label": "Name", "type": "text"},
            {"selector": "#new-resume", "label": "Upload Resume", "type": "file"},
        ]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new-resume"
        assert result[0]["file_key"] == "resume"

    def test_no_file_fallback_with_multiple_file_inputs(self):
        """Does not match file inputs when multiple exist (ambiguous)."""
        draft = [{"selector": "#old-resume", "file_key": "resume"}]
        form = [
            {"selector": "#file1", "label": "Resume", "type": "file"},
            {"selector": "#file2", "label": "Cover Letter", "type": "file"},
        ]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 0

    def test_no_match_returns_empty(self):
        """Returns empty list when no fields match."""
        draft = [{"selector": "#old", "label": "Phone Number", "value": "555"}]
        form = [{"selector": "#new", "label": "Email Address", "type": "email"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 0

    def test_empty_inputs(self):
        """Handles empty draft or form inputs."""
        assert AutoApplyManager._match_fields_by_label([], []) == []
        assert AutoApplyManager._match_fields_by_label(
            [{"selector": "#x", "label": "Name", "value": "John"}], []
        ) == []
        assert AutoApplyManager._match_fields_by_label(
            [], [{"selector": "#x", "label": "Name", "type": "text"}]
        ) == []

    def test_preserves_file_url(self):
        """Copies file_url and file_name from draft to matched field."""
        draft = [
            {"selector": "#old", "label": "Resume", "file_url": "https://gcs/signed", "file_name": "resume.pdf"},
        ]
        form = [{"selector": "#new", "label": "Resume", "type": "file"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["file_url"] == "https://gcs/signed"
        assert result[0]["file_name"] == "resume.pdf"

    def test_no_duplicate_matching(self):
        """Each form field is matched at most once."""
        draft = [
            {"selector": "#a", "label": "Name", "value": "John"},
            {"selector": "#b", "label": "Name", "value": "Jane"},
        ]
        form = [{"selector": "#field", "label": "Name", "type": "text"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["value"] == "John"

    def test_fuzzy_match(self):
        """Fuzzy matches labels with high similarity (>= 0.8)."""
        draft = [{"selector": "#old", "label": "First Name", "value": "John"}]
        form = [{"selector": "#new", "label": "First name", "type": "text"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#new"
        assert result[0]["value"] == "John"

    def test_fuzzy_below_threshold_rejected(self):
        """Rejects fuzzy matches below 0.8 threshold."""
        draft = [{"selector": "#old", "label": "Phone Number", "value": "555"}]
        form = [{"selector": "#new", "label": "Full Name", "type": "text"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 0

    def test_fuzzy_ambiguous_skip(self):
        """Skips fuzzy match when multiple candidates above threshold."""
        draft = [{"selector": "#old", "label": "Name", "value": "John"}]
        # Both "Name (first)" and "Name (last)" are above 0.8 similarity to "Name"
        form = [
            {"selector": "#first", "label": "Name First", "type": "text"},
            {"selector": "#last", "label": "Name Last", "type": "text"},
        ]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 0

    def test_exact_preferred_over_fuzzy(self):
        """Exact match is used even when fuzzy match exists."""
        draft = [{"selector": "#old", "label": "Email Address", "value": "a@b.com"}]
        form = [
            {"selector": "#exact", "label": "Email Address", "type": "email"},
            {"selector": "#fuzzy", "label": "Email Addresss", "type": "email"},
        ]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["selector"] == "#exact"

    def test_type_propagated_from_draft(self):
        """Type from draft field is propagated to result."""
        draft = [{"selector": "#old", "label": "Gender", "value": "Male", "type": "button_group"}]
        form = [{"selector": "#new", "label": "Gender", "type": "button_group"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["type"] == "button_group"
        assert result[0]["selector"] == "#new"

    def test_type_propagated_from_form_when_draft_missing(self):
        """Type from current form field is used when draft has no type."""
        draft = [{"selector": "#old", "label": "Location", "value": "NYC"}]
        form = [{"selector": "#new", "label": "Location", "type": "combobox"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["type"] == "combobox"

    def test_draft_type_preferred_over_form_type(self):
        """Draft type takes priority over form field type."""
        draft = [{"selector": "#old", "label": "Role", "value": "Engineer", "type": "combobox"}]
        form = [{"selector": "#new", "label": "Role", "type": "select"}]

        result = AutoApplyManager._match_fields_by_label(draft, form)

        assert len(result) == 1
        assert result[0]["type"] == "combobox"


class TestNormalizeLabel:
    """Tests for label normalization edge cases."""

    def test_strips_markers(self):
        assert AutoApplyManager._normalize_label("Full Name*:") == "full name"

    def test_strips_question_mark(self):
        assert AutoApplyManager._normalize_label("Are you over 18?") == "are you over 18"

    def test_collapses_whitespace(self):
        assert AutoApplyManager._normalize_label("  First   Name  ") == "first name"

    def test_lowercases(self):
        assert AutoApplyManager._normalize_label("EMAIL ADDRESS") == "email address"

    def test_empty_string(self):
        assert AutoApplyManager._normalize_label("") == ""

    def test_only_markers(self):
        assert AutoApplyManager._normalize_label("*:?") == ""

    def test_unicode(self):
        assert AutoApplyManager._normalize_label("Résumé") == "résumé"


class TestMergeFields:
    """Tests for field merging with normalized labels."""

    def test_normalized_merge_deduplicates_labels(self):
        """Fields with same normalized label are merged (new overwrites old)."""
        manager = AutoApplyManager()
        existing = [
            {"selector": "#name", "label": "Full Name*", "value": "John"},
        ]
        new = [
            {"selector": "#name-v2", "label": "full name", "value": "Jane"},
        ]

        result = manager._merge_fields(existing, new)

        assert len(result) == 1
        assert result[0]["value"] == "Jane"

    def test_selector_fallback_when_no_label(self):
        """Fields without labels fall back to selector as merge key."""
        manager = AutoApplyManager()
        existing = [
            {"selector": "#phone", "value": "555-1234"},
        ]
        new = [
            {"selector": "#phone", "value": "555-5678"},
        ]

        result = manager._merge_fields(existing, new)

        assert len(result) == 1
        assert result[0]["value"] == "555-5678"


class TestOpenAndFillDraft:
    """Tests for the open_and_fill_draft orchestration method."""

    @pytest.mark.asyncio
    async def test_happy_path(self, auto_apply_manager, mock_job, mock_tracking):
        """Full flow: extract → load draft → match → fill."""
        form_inputs = [
            {"selector": "#name", "label": "Full Name", "type": "text"},
            {"selector": "#email", "label": "Email", "type": "email"},
        ]

        extract_response = {
            "found": True,
            "navigated": False,
            "final_url": mock_job.application_url,
            "tab_id": 42,
            "inputs": form_inputs,
            "submit_button": {"text": "Submit"},
        }

        fill_response = {
            "success": True,
            "results": [
                {"selector": "#name", "success": True},
                {"selector": "#email", "success": True},
            ],
        }

        draft_data = {
            "fields": [
                {"selector": "#old-name", "label": "Full Name", "value": "John Doe"},
                {"selector": "#old-email", "label": "Email", "value": "john@example.com"},
            ],
            "filled_at": "2026-02-01T10:00:00",
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.update_job = AsyncMock()
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=draft_data)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(
                side_effect=[extract_response, fill_response]
            )

            result = await auto_apply_manager.open_and_fill_draft("user-123", "job-123")

            assert result["success"] is True
            assert result["tab_id"] == 42
            assert result["fields_matched"] == 2
            assert result["fields_total"] == 2

    @pytest.mark.asyncio
    async def test_no_draft(self, auto_apply_manager, mock_job, mock_tracking):
        """Returns error when no draft exists."""
        extract_response = {
            "found": True,
            "navigated": False,
            "final_url": mock_job.application_url,
            "tab_id": 42,
            "inputs": [{"selector": "#name", "label": "Name", "type": "text"}],
            "submit_button": {"text": "Submit"},
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=None)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extract_response)

            result = await auto_apply_manager.open_and_fill_draft("user-123", "job-123")

            assert result["success"] is False
            assert "No saved draft" in result["error"]
            assert result["tab_id"] == 42

    @pytest.mark.asyncio
    async def test_form_not_found(self, auto_apply_manager, mock_job, mock_tracking):
        """Returns error when form extraction fails."""
        extract_response = {
            "found": False,
            "error": "No form found",
            "final_url": mock_job.application_url,
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(return_value=extract_response)

            result = await auto_apply_manager.open_and_fill_draft("user-123", "job-123")

            assert result["success"] is False
            assert "No form found" in result["error"]

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, auto_apply_manager, mock_job, mock_tracking):
        """Raises ValidationException when extension is not connected."""
        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_ext.is_connected.return_value = False

            with pytest.raises(ValidationException):
                await auto_apply_manager.open_and_fill_draft("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_skips_draft_save(self, auto_apply_manager, mock_job, mock_tracking):
        """open_and_fill_draft does not re-save the draft (already saved from original fill)."""
        extract_response = {
            "found": True,
            "navigated": False,
            "final_url": mock_job.application_url,
            "tab_id": 42,
            "inputs": [{"selector": "#name", "label": "Full Name", "type": "text"}],
            "submit_button": {"text": "Submit"},
        }

        fill_response = {
            "success": True,
            "results": [{"selector": "#name", "success": True}],
        }

        draft_data = {
            "fields": [{"selector": "#old-name", "label": "Full Name", "value": "John"}],
            "filled_at": "2026-02-01T10:00:00",
        }

        with (
            patch("melting.core.auto_apply_manager.companies_dao") as mock_companies,
            patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_tracking_dao,
            patch("melting.core.auto_apply_manager.extension_manager") as mock_ext,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_tracking_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_tracking_dao.get_application_draft = AsyncMock(return_value=draft_data)
            mock_tracking_dao.save_application_draft = AsyncMock()
            mock_ext.is_connected.return_value = True
            mock_ext.send_message_and_wait = AsyncMock(
                side_effect=[extract_response, fill_response]
            )

            result = await auto_apply_manager.open_and_fill_draft("user-123", "job-123")

            assert result["success"] is True
            mock_tracking_dao.save_application_draft.assert_not_called()


class TestMarkSubmittedFromExtension:
    """Tests for mark_submitted_from_extension."""

    @pytest.mark.asyncio
    async def test_marks_submitted(self, auto_apply_manager, mock_tracking):
        """Marks job as submitted when valid."""
        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_dao.mark_application_submitted = AsyncMock()

            await auto_apply_manager.mark_submitted_from_extension(
                user_id="user-123",
                job_id="job-123",
            )

            mock_dao.mark_application_submitted.assert_called_once_with(
                job_id="job-123",
                user_id="user-123",
            )

    @pytest.mark.asyncio
    async def test_ignores_untracked_job(self, auto_apply_manager):
        """Silently ignores untracked jobs."""
        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=None)
            mock_dao.mark_application_submitted = AsyncMock()

            await auto_apply_manager.mark_submitted_from_extension(
                user_id="user-123", job_id="bad-job"
            )

            mock_dao.mark_application_submitted.assert_not_called()

    @pytest.mark.asyncio
    async def test_ignores_already_applied(self, auto_apply_manager):
        """Silently ignores jobs already marked as applied."""
        mock_tracking = MagicMock()
        mock_tracking.status = "applied"
        mock_tracking.application_state = "submitted"

        with patch("melting.core.auto_apply_manager.job_tracking_dao") as mock_dao:
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_dao.mark_application_submitted = AsyncMock()

            await auto_apply_manager.mark_submitted_from_extension(
                user_id="user-123", job_id="job-123"
            )

            mock_dao.mark_application_submitted.assert_not_called()
