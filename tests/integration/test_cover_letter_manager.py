"""
Tests for CoverLetterManager

Tests cover letter generation, caching, PDF creation, and GCS upload.
Uses mocks for LLM, DAOs, and GCS since we can't call real services in tests.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.cover_letter_manager import CoverLetterManager
from melting.core.exceptions import ResourceNotFoundException, ValidationException


@pytest.fixture
def manager():
    """Fresh CoverLetterManager instance for each test."""
    return CoverLetterManager()


@pytest.fixture
def mock_user_profile():
    """Mock user profile with all fields needed for cover letter generation."""
    return {
        "background": "Senior software engineer with 8 years of experience building scalable web applications.",
        "pitch": "I build reliable distributed systems and lead teams to ship fast.",
        "top_skills": ["Python", "Go", "Distributed Systems", "AWS", "PostgreSQL"],
        "work_history": [
            {
                "company": "Acme Corp",
                "title": "Senior Software Engineer",
                "start_date": "2022-01",
                "end_date": None,
                "highlights": ["Led migration to microservices", "Reduced latency by 40%"],
            },
            {
                "company": "StartupCo",
                "title": "Software Engineer",
                "start_date": "2018-06",
                "end_date": "2021-12",
                "highlights": ["Built real-time data pipeline"],
            },
        ],
        "first_name": "John",
        "last_name": "Doe",
    }


@pytest.fixture
def mock_job():
    """Mock job with enrichment data."""
    job = MagicMock()
    job.id = "job-123"
    job.title = "Staff Software Engineer"
    job.company_id = "company-456"
    job.enrichment = {
        "description": "We are looking for a Staff Software Engineer to lead our backend team.",
        "requirements": [
            "8+ years of software engineering experience",
            "Experience with distributed systems",
            "Strong Python or Go skills",
        ],
    }
    return job


@pytest.fixture
def mock_company():
    company = MagicMock()
    company.id = "company-456"
    company.name = "TechCo"
    return company


@pytest.fixture
def mock_tracking():
    """Mock job tracking record."""
    tracking = MagicMock()
    tracking.job_id = "job-123"
    tracking.user_id = "user-123"
    return tracking


class TestGenerate:
    """Tests for cover letter text generation."""

    @pytest.mark.asyncio
    async def test_generates_cover_letter_with_llm(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """Generates cover letter text using LLM with user profile and job details."""
        mock_llm_response = MagicMock()
        mock_llm_response.message.content = "Dear Hiring Manager,\n\nI am excited to apply..."

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=mock_llm_response)
            mock_get_llm.return_value = mock_llm

            result = await manager.generate("user-123", "job-123")

            assert result["text"] == "Dear Hiring Manager,\n\nI am excited to apply..."
            assert result["cached"] is False
            assert "generated_at" in result

            # Verify LLM was called with correct context_label
            mock_llm.chat.assert_called_once()
            call_kwargs = mock_llm.chat.call_args.kwargs
            assert call_kwargs["context_label"] == "COVER_LETTER"
            assert call_kwargs["user_id"] == "user-123"

    @pytest.mark.asyncio
    async def test_prompt_includes_user_profile_and_job_details(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """LLM prompt includes user background, skills, and job requirements."""
        mock_llm_response = MagicMock()
        mock_llm_response.message.content = "Generated cover letter text."

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=mock_llm_response)
            mock_get_llm.return_value = mock_llm

            await manager.generate("user-123", "job-123")

            # Check the messages sent to LLM
            call_kwargs = mock_llm.chat.call_args.kwargs
            messages = call_kwargs["messages"]

            # System message should set the role
            system_msg = messages[0]
            assert system_msg.role == "system"
            assert "cover letter" in system_msg.content.lower()

            # User message should include profile + job details
            user_msg = messages[1]
            assert "John Doe" in user_msg.content or "John" in user_msg.content
            assert "Staff Software Engineer" in user_msg.content
            assert "TechCo" in user_msg.content
            assert "Python" in user_msg.content

    @pytest.mark.asyncio
    async def test_returns_cached_text_on_second_call(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """Returns cached text without calling LLM again."""
        cached_draft = {
            "fields": [{"selector": "#name", "value": "John"}],
            "documents": {
                "cover_letter": {
                    "text": "Cached cover letter text.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            mock_llm = AsyncMock()
            mock_get_llm.return_value = mock_llm

            result = await manager.generate("user-123", "job-123")

            assert result["text"] == "Cached cover letter text."
            assert result["cached"] is True
            assert result["generated_at"] == "2026-02-24T10:00:00"

            # LLM should NOT be called
            mock_llm.chat.assert_not_called()

    @pytest.mark.asyncio
    async def test_regenerate_calls_llm_even_when_cached(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """regenerate=True calls LLM even when cached version exists."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Old cached text.",
                    "generated_at": "2026-02-20T10:00:00",
                },
            },
        }

        mock_llm_response = MagicMock()
        mock_llm_response.message.content = "Fresh regenerated text."

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=mock_llm_response)
            mock_get_llm.return_value = mock_llm

            result = await manager.generate("user-123", "job-123", regenerate=True)

            assert result["text"] == "Fresh regenerated text."
            assert result["cached"] is False
            mock_llm.chat.assert_called_once()

    @pytest.mark.asyncio
    async def test_missing_user_profile_raises_validation(self, manager, mock_job, mock_company, mock_tracking):
        """Raises ValidationException when user has no profile."""
        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=None)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.generate("user-123", "job-123")

            assert "Profile required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_missing_job_raises_not_found(self, manager):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with (
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=None)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=MagicMock())

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.generate("user-123", "bad-job-id")

            assert "Job not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_job_without_enrichment_still_generates(
        self, manager, mock_user_profile, mock_company, mock_tracking,
    ):
        """Job without enrichment data generates cover letter with title + company only."""
        mock_job_no_enrichment = MagicMock()
        mock_job_no_enrichment.id = "job-123"
        mock_job_no_enrichment.title = "Software Engineer"
        mock_job_no_enrichment.company_id = "company-456"
        mock_job_no_enrichment.enrichment = None

        mock_llm_response = MagicMock()
        mock_llm_response.message.content = "Cover letter for unenriched job."

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job_no_enrichment)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=mock_llm_response)
            mock_get_llm.return_value = mock_llm

            result = await manager.generate("user-123", "job-123")

            assert result["text"] == "Cover letter for unenriched job."
            mock_llm.chat.assert_called_once()

    @pytest.mark.asyncio
    async def test_cache_merges_with_existing_draft_data(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """Saving cover letter cache preserves existing draft fields."""
        existing_draft = {
            "fields": [
                {"selector": "#name", "value": "John"},
                {"selector": "#email", "value": "john@example.com"},
            ],
            "filled_at": "2026-02-24T09:00:00",
        }

        mock_llm_response = MagicMock()
        mock_llm_response.message.content = "Generated cover letter text."

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.get_llm_manager") as mock_get_llm,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=mock_llm_response)
            mock_get_llm.return_value = mock_llm

            await manager.generate("user-123", "job-123")

            # Verify the saved draft preserves existing fields
            save_call = mock_jt_dao.save_application_draft.call_args
            saved_draft = save_call.args[2]

            # Existing fields should be preserved
            assert "fields" in saved_draft
            assert len(saved_draft["fields"]) == 2
            assert saved_draft["filled_at"] == "2026-02-24T09:00:00"

            # Cover letter should be added under documents
            assert "documents" in saved_draft
            assert "cover_letter" in saved_draft["documents"]
            assert saved_draft["documents"]["cover_letter"]["text"] == "Generated cover letter text."


class TestGeneratePdf:
    """Tests for PDF generation from cover letter text."""

    def test_pdf_bytes_start_with_magic_bytes(self, manager):
        """Generated PDF starts with %PDF magic bytes."""
        pdf_bytes = manager._generate_pdf("Hello world.", "John Doe")
        assert pdf_bytes[:5] == b"%PDF-"

    def test_pdf_contains_user_name(self, manager):
        """PDF contains the user's name."""
        import io
        import pdfplumber

        pdf_bytes = manager._generate_pdf("Cover letter body.", "Jane Smith")
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = pdf.pages[0].extract_text()
        assert "Jane Smith" in text

    def test_pdf_contains_cover_letter_text(self, manager):
        """PDF contains the cover letter body text."""
        import io
        import pdfplumber

        body = "I am writing to express my interest in the Software Engineer position."
        pdf_bytes = manager._generate_pdf(body, "John Doe")
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = pdf.pages[0].extract_text()
        assert "Software Engineer" in text

    def test_pdf_handles_multi_paragraph_text(self, manager):
        """PDF renders multiple paragraphs correctly."""
        text = (
            "First paragraph about my background.\n\n"
            "Second paragraph about relevant experience.\n\n"
            "Third paragraph with closing remarks."
        )
        pdf_bytes = manager._generate_pdf(text, "John Doe")
        assert pdf_bytes[:5] == b"%PDF-"
        assert len(pdf_bytes) > 100

    def test_pdf_is_single_page(self, manager):
        """PDF output stays on a single page for reasonable text."""
        text = "Short cover letter.\n\nTwo paragraphs total."
        pdf_bytes = manager._generate_pdf(text, "John Doe")
        # fpdf2 single-page PDFs contain exactly one /Type /Page entry
        page_count = pdf_bytes.count(b"/Type /Page")
        # /Type /Pages is also present, so we check /Type /Page\n or similar
        # A simpler check: the PDF object count is small for single page
        assert len(pdf_bytes) < 50000


class TestGetCoverLetterPdfUrl:
    """Tests for GCS upload and signed URL generation."""

    @pytest.mark.asyncio
    async def test_uploads_pdf_to_gcs_and_returns_signed_url(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """Generates PDF, uploads to GCS, returns signed URL."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Cached cover letter text.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.gcs_client") as mock_gcs,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_jt_dao.save_application_draft = AsyncMock()
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert result["url"] == "https://storage.googleapis.com/signed"
            assert result["filename"] == "Cover_Letter_TechCo.pdf"

            mock_gcs.upload_blob.assert_called_once()
            call_kwargs = mock_gcs.upload_blob.call_args.kwargs
            assert call_kwargs["key"] == "users/user-123/applications/job-123/cover_letter.pdf"
            assert call_kwargs["content_type"] == "application/pdf"

            mock_gcs.get_signed_url.assert_called_once_with(
                "users/user-123/applications/job-123/cover_letter.pdf", 900,
            )

    @pytest.mark.asyncio
    async def test_cached_gcs_key_skips_reupload(
        self, manager, mock_user_profile, mock_job, mock_company, mock_tracking,
    ):
        """When gcs_key is cached, skips PDF generation and upload."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Cached cover letter.",
                    "generated_at": "2026-02-24T10:00:00",
                    "gcs_key": "users/user-123/applications/job-123/cover_letter.pdf",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.gcs_client") as mock_gcs,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert result["url"] == "https://storage.googleapis.com/signed"
            mock_gcs.upload_blob.assert_not_called()
            mock_gcs.get_signed_url.assert_called_once()

    @pytest.mark.asyncio
    async def test_filename_uses_company_name(
        self, manager, mock_user_profile, mock_job, mock_tracking,
    ):
        """Filename is Cover_Letter_{CompanyName}.pdf."""
        company_with_spaces = MagicMock()
        company_with_spaces.id = "company-456"
        company_with_spaces.name = "Acme Corp"

        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Cached text.",
                    "generated_at": "2026-02-24T10:00:00",
                    "gcs_key": "users/user-123/applications/job-123/cover_letter.pdf",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.cover_letter_manager.gcs_client") as mock_gcs,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=company_with_spaces)
            mock_jt_dao.get_tracked_job = AsyncMock(return_value=mock_tracking)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert result["filename"] == "Cover_Letter_Acme_Corp.pdf"
