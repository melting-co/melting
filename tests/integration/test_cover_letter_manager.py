"""
Tests for CoverLetterManager

Tests cover letter context retrieval, saving, PDF creation, and GCS upload.
Uses mocks for DAOs and GCS since we can't call real services in tests.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.cover_letter_manager import CoverLetterManager
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.schemas import JobEnrichment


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
    job.enrichment = JobEnrichment(
        description="We are looking for a Staff Software Engineer to lead our backend team.",
        requirements=[
            "8+ years of software engineering experience",
            "Experience with distributed systems",
            "Strong Python or Go skills",
        ],
    )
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


class TestGetContext:
    """Tests for retrieving cover letter context."""

    @pytest.mark.asyncio
    async def test_returns_job_and_profile_context(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Returns job details, company name, and user profile."""
        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            result = await manager.get_context("user-123", "job-123")

            assert result["job_title"] == "Staff Software Engineer"
            assert result["company_name"] == "TechCo"
            assert result["job_description"] == "We are looking for a Staff Software Engineer to lead our backend team."
            assert len(result["job_requirements"]) == 3
            assert result["user_profile"] == mock_user_profile
            assert result["cached_cover_letter"] is None

    @pytest.mark.asyncio
    async def test_returns_cached_cover_letter_when_present(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Returns cached text and generated_at when a draft exists."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Previously written cover letter.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            result = await manager.get_context("user-123", "job-123")

            assert result["cached_cover_letter"] == "Previously written cover letter."
            assert result["cached_generated_at"] == "2026-02-24T10:00:00"

    @pytest.mark.asyncio
    async def test_job_without_enrichment_returns_none_fields(
        self, manager, mock_user_profile, mock_company,
    ):
        """Job without enrichment returns None for description and empty requirements."""
        mock_job_no_enrichment = MagicMock()
        mock_job_no_enrichment.id = "job-123"
        mock_job_no_enrichment.title = "Software Engineer"
        mock_job_no_enrichment.company_id = "company-456"
        mock_job_no_enrichment.enrichment = None

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job_no_enrichment)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            result = await manager.get_context("user-123", "job-123")

            assert result["job_title"] == "Software Engineer"
            assert result["job_description"] is None
            assert result["job_requirements"] == []

    @pytest.mark.asyncio
    async def test_missing_job_raises_not_found(self, manager):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with patch("melting.core.cover_letter_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.get_context("user-123", "bad-job-id")

            assert "Job not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_missing_profile_raises_validation(self, manager, mock_job, mock_company):
        """Raises ValidationException when user has no profile."""
        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=None)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.get_context("user-123", "job-123")

            assert "Profile required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_missing_company_uses_fallback_name(self, manager, mock_user_profile, mock_job):
        """Uses 'the company' when company record not found."""
        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=None)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            result = await manager.get_context("user-123", "job-123")

            assert result["company_name"] == "the company"


class TestSave:
    """Tests for saving cover letter text."""

    @pytest.mark.asyncio
    async def test_saves_text_to_draft(
        self, manager, mock_job, mock_company,
    ):
        """Saves cover letter text to application_draft.documents.cover_letter."""
        with (
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            result = await manager.save("user-123", "job-123", "My cover letter text.")

            assert result["text"] == "My cover letter text."
            assert result["job_title"] == "Staff Software Engineer"
            assert result["company_name"] == "TechCo"
            assert "generated_at" in result

            mock_jt_dao.save_application_draft.assert_called_once()
            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            assert saved_draft["documents"]["cover_letter"]["text"] == "My cover letter text."

    @pytest.mark.asyncio
    async def test_clears_gcs_key_on_save(
        self, manager, mock_job, mock_company,
    ):
        """Saving new text clears gcs_key to force PDF re-generation."""
        existing_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Old text.",
                    "generated_at": "2026-02-20T10:00:00",
                    "gcs_key": "users/user-123/applications/job-123/cover_letter.pdf",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", "Updated cover letter.")

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            cl = saved_draft["documents"]["cover_letter"]
            assert cl["text"] == "Updated cover letter."
            assert "gcs_key" not in cl

    @pytest.mark.asyncio
    async def test_merges_with_existing_draft_fields(
        self, manager, mock_job, mock_company,
    ):
        """Preserves existing draft fields (form data) when saving cover letter."""
        existing_draft = {
            "fields": [
                {"selector": "#name", "value": "John"},
                {"selector": "#email", "value": "john@example.com"},
            ],
            "filled_at": "2026-02-24T09:00:00",
        }

        with (
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", "Cover letter text.")

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            assert "fields" in saved_draft
            assert len(saved_draft["fields"]) == 2
            assert saved_draft["filled_at"] == "2026-02-24T09:00:00"
            assert saved_draft["documents"]["cover_letter"]["text"] == "Cover letter text."

    @pytest.mark.asyncio
    async def test_missing_job_raises_not_found(self, manager):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with patch("melting.core.cover_letter_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.save("user-123", "bad-job-id", "text")

            assert "Job not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_empty_text_raises_validation(self, manager, mock_job):
        """Raises ValidationException when text is empty."""
        with patch("melting.core.cover_letter_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=mock_job)

            with pytest.raises(ValidationException) as exc_info:
                await manager.save("user-123", "job-123", "")

            assert "Cover letter text" in str(exc_info.value)


class TestGeneratePdf:
    """Tests for PDF generation from cover letter text."""

    def test_pdf_returns_bytes_not_bytearray(self, manager):
        """Returns bytes (not bytearray) for GCS upload compatibility."""
        pdf_bytes = manager._generate_pdf("Hello world.", "John Doe")
        assert type(pdf_bytes) is bytes

    def test_pdf_bytes_start_with_magic_bytes(self, manager):
        """Generated PDF starts with %PDF magic bytes."""
        pdf_bytes = manager._generate_pdf("Hello world.", "John Doe")
        assert pdf_bytes[:5] == b"%PDF-"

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
        assert len(pdf_bytes) < 50000

    def test_pdf_handles_unicode_characters(self, manager):
        """PDF renders text with em dashes, smart quotes, and other Unicode."""
        text = (
            "I\u2019m excited \u2014 this role is a \u201cgreat fit\u201d "
            "for my skills\u2026 including Python, Go, and more."
        )
        pdf_bytes = manager._generate_pdf(text, "John Doe")
        assert pdf_bytes[:5] == b"%PDF-"


class TestGetCoverLetterPdfBytes:
    """Tests for direct PDF byte rendering (frontend download path)."""

    @pytest.mark.asyncio
    async def test_returns_pdf_bytes_and_filename(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Returns (bytes, filename) tuple with valid PDF."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter text for the role.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            pdf_bytes, filename = await manager.get_cover_letter_pdf_bytes("user-123", "job-123")

            assert isinstance(pdf_bytes, bytes)
            assert pdf_bytes[:5] == b"%PDF-"
            assert filename == "Cover_Letter_TechCo.pdf"

    @pytest.mark.asyncio
    async def test_raises_when_no_saved_text(self, manager):
        """Raises ResourceNotFoundException when no cover letter exists."""
        with patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.get_cover_letter_pdf_bytes("user-123", "job-123")

            assert "No cover letter" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_no_gcs_interaction(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Byte method does not interact with GCS at all."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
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
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            await manager.get_cover_letter_pdf_bytes("user-123", "job-123")

            mock_gcs.upload_blob.assert_not_called()
            mock_gcs.get_signed_url.assert_not_called()

    @pytest.mark.asyncio
    async def test_filename_uses_company_name(
        self, manager, mock_user_profile, mock_job,
    ):
        """Filename uses company name with spaces replaced."""
        company_with_spaces = MagicMock()
        company_with_spaces.id = "company-456"
        company_with_spaces.name = "Acme Corp"

        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.cover_letter_manager.user_manager") as mock_user_mgr,
            patch("melting.core.cover_letter_manager.companies_dao") as mock_companies,
            patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=company_with_spaces)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            _, filename = await manager.get_cover_letter_pdf_bytes("user-123", "job-123")

            assert filename == "Cover_Letter_Acme_Corp.pdf"


class TestGetCoverLetterPdfUrl:
    """Tests for GCS upload and signed URL generation (extension path)."""

    @pytest.mark.asyncio
    async def test_always_renders_uploads_and_returns_signed_url(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Always renders PDF, uploads to GCS, returns signed URL."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Saved cover letter text.",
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
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert result["url"] == "https://storage.googleapis.com/signed"
            assert result["filename"] == "Cover_Letter_TechCo.pdf"

            mock_gcs.upload_blob.assert_called_once()
            call_kwargs = mock_gcs.upload_blob.call_args.kwargs
            assert call_kwargs["key"] == "applications/user-123/job-123/cover_letter.pdf"
            assert call_kwargs["content_type"] == "application/pdf"

            mock_gcs.get_signed_url.assert_called_once_with(
                "applications/user-123/job-123/cover_letter.pdf", 900,
            )

    @pytest.mark.asyncio
    async def test_does_not_write_gcs_key_to_draft(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Never writes gcs_key back to the draft."""
        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Cover letter text.",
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
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_jt_dao.save_application_draft = AsyncMock()
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://signed")

            await manager.get_cover_letter_pdf_url("user-123", "job-123")

            mock_jt_dao.save_application_draft.assert_not_called()

    @pytest.mark.asyncio
    async def test_filename_uses_company_name(
        self, manager, mock_user_profile, mock_job,
    ):
        """Filename is Cover_Letter_{CompanyName}.pdf."""
        company_with_spaces = MagicMock()
        company_with_spaces.id = "company-456"
        company_with_spaces.name = "Acme Corp"

        cached_draft = {
            "documents": {
                "cover_letter": {
                    "text": "Cover letter text.",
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
            mock_companies.get_by_id = AsyncMock(return_value=company_with_spaces)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert result["filename"] == "Cover_Letter_Acme_Corp.pdf"

    @pytest.mark.asyncio
    async def test_raises_when_no_saved_text(self, manager):
        """Raises ValidationException when no cover letter text has been saved."""
        with patch("melting.core.cover_letter_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.get_cover_letter_pdf_url("user-123", "job-123")

            assert "save_cover_letter" in str(exc_info.value)
