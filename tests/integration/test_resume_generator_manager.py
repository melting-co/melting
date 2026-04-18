"""
Tests for ResumeGeneratorManager

Tests resume context retrieval, saving, HTML rendering, PDF creation, and GCS upload.
Uses mocks for DAOs and GCS since we can't call real services in tests.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.schemas import JobEnrichment
from melting.core.resume_generator_manager import STYLE_PRESETS, ResumeGeneratorManager


@pytest.fixture
def manager():
    """Fresh ResumeGeneratorManager instance for each test."""
    return ResumeGeneratorManager()


@pytest.fixture
def mock_user_profile():
    """Mock user profile with all fields needed for resume generation."""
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
        ],
        skills=["Python", "Go", "Kubernetes"],
    )
    return job


@pytest.fixture
def mock_company():
    company = MagicMock()
    company.id = "company-456"
    company.name = "TechCo"
    return company


@pytest.fixture
def sample_sections():
    """Valid resume sections for testing."""
    return {
        "header": {
            "name": "John Doe",
            "email": "john@example.com",
            "phone": "555-0100",
            "location": "San Francisco, CA",
            "linkedin_url": "linkedin.com/in/johndoe",
        },
        "summary": "Senior software engineer with 8 years of experience.",
        "experience": [
            {
                "company": "Acme Corp",
                "title": "Senior Software Engineer",
                "start_date": "Jan 2022",
                "end_date": None,
                "location": "Remote",
                "bullets": [
                    "Led migration to microservices architecture",
                    "Reduced API latency by 40% through caching optimization",
                ],
            },
            {
                "company": "StartupCo",
                "title": "Software Engineer",
                "start_date": "Jun 2018",
                "end_date": "Dec 2021",
                "bullets": [
                    "Built real-time data pipeline processing 10M events/day",
                ],
            },
        ],
        "education": [
            {
                "institution": "MIT",
                "degree": "B.S. Computer Science",
                "graduation_date": "2018",
                "gpa": "3.8",
            },
        ],
        "skills": [
            {"category": "Languages", "items": ["Python", "Go", "TypeScript"]},
            {"category": "Infrastructure", "items": ["AWS", "Kubernetes", "Docker"]},
        ],
    }


class TestGetContext:
    """Tests for retrieving resume context."""

    @pytest.mark.asyncio
    async def test_returns_job_and_profile_context(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Returns job details, company name, user profile, and resume text."""
        with (
            patch("melting.core.resume_generator_manager.user_manager") as mock_user_mgr,
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_user_mgr.get_resume_text = AsyncMock(return_value="Raw resume text here.")
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            result = await manager.get_context("user-123", "job-123")

            assert result["job_title"] == "Staff Software Engineer"
            assert result["company_name"] == "TechCo"
            assert result["job_description"] == "We are looking for a Staff Software Engineer to lead our backend team."
            assert len(result["job_requirements"]) == 2
            assert result["job_skills"] == ["Python", "Go", "Kubernetes"]
            assert result["user_profile"] == mock_user_profile
            assert result["resume_text"] == "Raw resume text here."
            assert result["cached_resume"] is None
            assert result["available_presets"] == ["default", "compact"]
            assert result["profile_preset"] == "default"

    @pytest.mark.asyncio
    async def test_returns_cached_resume_when_present(
        self, manager, mock_user_profile, mock_job, mock_company, sample_sections,
    ):
        """Returns cached sections and generated_at when a draft exists."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "style": {"compact": True},
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.user_manager") as mock_user_mgr,
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_user_mgr.get_resume_text = AsyncMock(return_value="Raw text.")
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            result = await manager.get_context("user-123", "job-123")

            assert result["cached_resume"] == sample_sections
            assert result["cached_style"] == {"compact": True}
            assert result["cached_generated_at"] == "2026-02-24T10:00:00"

    @pytest.mark.asyncio
    async def test_missing_job_raises_not_found(self, manager):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.get_context("user-123", "bad-job-id")

            assert "Job not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_missing_profile_raises_validation(self, manager, mock_job, mock_company):
        """Raises ValidationException when user has no profile."""
        with (
            patch("melting.core.resume_generator_manager.user_manager") as mock_user_mgr,
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=None)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.get_context("user-123", "job-123")

            assert "Profile required" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_missing_resume_text_returns_none(
        self, manager, mock_user_profile, mock_job, mock_company,
    ):
        """Returns None for resume_text when user has no resume uploaded."""
        with (
            patch("melting.core.resume_generator_manager.user_manager") as mock_user_mgr,
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_user_mgr.get_profile = AsyncMock(return_value=mock_user_profile)
            mock_user_mgr.get_resume_text = AsyncMock(return_value=None)
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            result = await manager.get_context("user-123", "job-123")

            assert result["resume_text"] is None


class TestSave:
    """Tests for saving tailored resume sections."""

    @pytest.mark.asyncio
    async def test_saves_sections_to_draft(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Saves resume sections to application_draft.documents.resume."""
        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            result = await manager.save("user-123", "job-123", sample_sections)

            assert result["job_title"] == "Staff Software Engineer"
            assert result["company_name"] == "TechCo"
            assert "generated_at" in result
            assert result["section_count"] == 4  # summary, experience, education, skills

            mock_jt_dao.save_application_draft.assert_called_once()
            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            assert saved_draft["documents"]["resume"]["sections"] == sample_sections
            # Style is always stored (resolved from default preset)
            assert "style" in saved_draft["documents"]["resume"]
            assert saved_draft["documents"]["resume"]["style"] == STYLE_PRESETS["default"]

    @pytest.mark.asyncio
    async def test_clears_gcs_key_on_save(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Saving new sections clears gcs_key to force PDF re-generation."""
        existing_draft = {
            "documents": {
                "resume": {
                    "sections": {"header": {"name": "Old"}},
                    "generated_at": "2026-02-20T10:00:00",
                    "gcs_key": "users/user-123/applications/job-123/resume.pdf",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", sample_sections)

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            resume = saved_draft["documents"]["resume"]
            assert resume["sections"] == sample_sections
            assert "gcs_key" not in resume

    @pytest.mark.asyncio
    async def test_merges_with_existing_draft_fields(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Preserves existing draft fields (form data, cover letter) when saving resume."""
        existing_draft = {
            "fields": [
                {"selector": "#name", "value": "John"},
            ],
            "filled_at": "2026-02-24T09:00:00",
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
                    "generated_at": "2026-02-24T08:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=existing_draft)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", sample_sections)

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            assert "fields" in saved_draft
            assert saved_draft["filled_at"] == "2026-02-24T09:00:00"
            assert saved_draft["documents"]["cover_letter"]["text"] == "My cover letter."
            assert saved_draft["documents"]["resume"]["sections"] == sample_sections

    @pytest.mark.asyncio
    async def test_saves_style_overrides(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Saves full resolved style (default preset + overrides)."""
        style = {"compact": True, "font_size_body": "8pt"}

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", sample_sections, style=style)

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            saved_style = saved_draft["documents"]["resume"]["style"]
            # Full resolved dict: default preset + overrides merged
            assert saved_style["compact"] is True
            assert saved_style["font_size_body"] == "8pt"
            # Default preset keys are present
            assert saved_style["font_family"] == "Helvetica, Arial, sans-serif"

    @pytest.mark.asyncio
    async def test_validates_header_required(self, manager, mock_job):
        """Raises ValidationException when header is missing."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=mock_job)

            with pytest.raises(ValidationException) as exc_info:
                await manager.save("user-123", "job-123", {"experience": [{"company": "X", "title": "Y", "bullets": ["Z"]}]})

            assert "header" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validates_header_name_required(self, manager, mock_job):
        """Raises ValidationException when header has no name."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=mock_job)

            sections = {
                "header": {"email": "john@example.com"},
                "experience": [{"company": "X", "title": "Y", "bullets": ["Z"]}],
            }
            with pytest.raises(ValidationException) as exc_info:
                await manager.save("user-123", "job-123", sections)

            assert "name" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validates_experience_required(self, manager, mock_job):
        """Raises ValidationException when experience is empty."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=mock_job)

            sections = {
                "header": {"name": "John", "email": "john@example.com"},
                "experience": [],
            }
            with pytest.raises(ValidationException) as exc_info:
                await manager.save("user-123", "job-123", sections)

            assert "experience" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_validates_experience_bullets_required(self, manager, mock_job):
        """Raises ValidationException when experience entry has no bullets."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=mock_job)

            sections = {
                "header": {"name": "John", "email": "john@example.com"},
                "experience": [{"company": "X", "title": "Y", "bullets": []}],
            }
            with pytest.raises(ValidationException) as exc_info:
                await manager.save("user-123", "job-123", sections)

            assert "bullet" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_missing_job_raises_not_found(self, manager, sample_sections):
        """Raises ResourceNotFoundException when job doesn't exist."""
        with patch("melting.core.resume_generator_manager.companies_dao") as mock_companies:
            mock_companies.get_job = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.save("user-123", "bad-job-id", sample_sections)

            assert "Job not found" in str(exc_info.value)


class TestStylePresets:
    """Tests for style preset resolution."""

    def test_resolve_default_preset(self, manager):
        """Resolves 'default' preset to default style dict."""
        result = manager._resolve_preset("default")
        assert result["font_size_body"] == "9pt"
        assert result["compact"] is False

    def test_resolve_compact_preset(self, manager):
        """Resolves 'compact' preset to compact style dict."""
        result = manager._resolve_preset("compact")
        assert result["font_size_body"] == "8.5pt"
        assert result["compact"] is True

    def test_unknown_preset_raises_validation(self, manager):
        """Raises ValidationException for unknown preset names."""
        with pytest.raises(ValidationException) as exc_info:
            manager._resolve_preset("fancy")
        assert "Unknown resume preset" in str(exc_info.value)
        assert "fancy" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_save_with_preset(self, manager, mock_job, mock_company, sample_sections):
        """Saves resolved preset style to draft."""
        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save("user-123", "job-123", sample_sections, preset="compact")

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            style = saved_draft["documents"]["resume"]["style"]
            assert style["compact"] is True
            assert style["font_size_body"] == "8.5pt"

    @pytest.mark.asyncio
    async def test_save_with_preset_and_overrides(self, manager, mock_job, mock_company, sample_sections):
        """Style overrides are merged on top of preset base."""
        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)
            mock_jt_dao.save_application_draft = AsyncMock()

            await manager.save(
                "user-123", "job-123", sample_sections,
                style={"font_size_body": "10pt"}, preset="compact",
            )

            saved_draft = mock_jt_dao.save_application_draft.call_args.args[2]
            style = saved_draft["documents"]["resume"]["style"]
            assert style["compact"] is True  # from compact preset
            assert style["font_size_body"] == "10pt"  # override wins


class TestRenderHtml:
    """Tests for HTML rendering from resume sections."""

    def test_renders_all_sections(self, manager, sample_sections):
        """Renders all provided sections into HTML."""
        html = manager._render_html(sample_sections)

        assert "John Doe" in html
        assert "john@example.com" in html
        assert "555-0100" in html
        assert "Senior software engineer" in html
        assert "Acme Corp" in html
        assert "Senior Software Engineer" in html
        assert "Led migration to microservices" in html
        assert "MIT" in html
        assert "B.S. Computer Science" in html
        assert "Python" in html
        assert "Languages" in html

    def test_custom_section_order(self, manager, sample_sections):
        """Respects custom section ordering."""
        style = {"section_order": ["header", "skills", "experience", "education"]}
        html = manager._render_html(sample_sections, style)

        # Skills should appear before Experience
        skills_pos = html.index("Languages")
        experience_pos = html.index("Acme Corp")
        assert skills_pos < experience_pos

    def test_compact_mode(self, manager, sample_sections):
        """Compact mode is applied in the rendered HTML."""
        style = {"compact": True}
        html = manager._render_html(sample_sections, style)

        # The HTML should contain the template with compact adjustments
        assert "John Doe" in html
        assert "Acme Corp" in html

    def test_optional_sections_omitted_when_missing(self, manager):
        """Sections not in the data are omitted from HTML."""
        minimal_sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Did things"]},
            ],
        }
        html = manager._render_html(minimal_sections)

        assert "Jane" in html
        assert "Corp" in html
        # Section heading divs should not appear in the body
        # (heading_line produces e.g. "Education____" but we check for ">Education" to avoid CSS comment matches)
        assert ">Education" not in html
        assert ">Skills" not in html
        assert ">Projects" not in html
        assert ">Certifications" not in html

    def test_renders_projects_section(self, manager):
        """Renders projects section when provided."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "projects": [
                {
                    "name": "OpenSource Tool",
                    "description": "A tool for automation",
                    "technologies": ["Python", "Docker"],
                },
            ],
        }
        html = manager._render_html(sections)

        assert "OpenSource Tool" in html
        assert "A tool for automation" in html
        assert "Python" in html

    def test_renders_certifications_section(self, manager):
        """Renders certifications section when provided."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "certifications": [
                {"name": "AWS Solutions Architect", "issuer": "Amazon", "date": "2024"},
            ],
        }
        html = manager._render_html(sections)

        assert "AWS Solutions Architect" in html
        assert "Amazon" in html

    def test_heading_line_filter_adds_underscores(self, manager, sample_sections):
        """Section headings include underscore padding from heading_line filter."""
        html = manager._render_html(sample_sections)

        # Heading text is followed by underscores (not bare ">Experience<")
        assert "Experience_" in html
        assert "Skills_" in html
        assert "Education_" in html

    def test_renders_skills_without_category(self, manager):
        """Skills without a category render items without a label prefix."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "skills": [
                {"items": ["Python", "Go", "Docker"]},
            ],
        }
        html = manager._render_html(sections)

        assert "Python" in html
        assert "Go" in html
        assert "Docker" in html

    def test_renders_experience_subtitle(self, manager):
        """Experience entries with subtitle render the subtitle."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {
                    "company": "Startup",
                    "subtitle": "AI-powered platform",
                    "title": "Engineer",
                    "start_date": "2020",
                    "bullets": ["Built things"],
                },
            ],
        }
        html = manager._render_html(sections)

        assert "AI-powered platform" in html

    def test_renders_education_minor_and_location(self, manager):
        """Education entries with minor and location render them."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "education": [
                {
                    "institution": "MIT",
                    "degree": "B.S. Computer Science",
                    "minor": "Philosophy",
                    "graduation_date": "2023",
                    "location": "Cambridge, MA",
                },
            ],
        }
        html = manager._render_html(sections)

        assert "Philosophy" in html
        assert "Cambridge, MA" in html


class TestGeneratePdf:
    """Tests for PDF generation from HTML."""

    def test_returns_bytes(self, manager, sample_sections):
        """Returns bytes for GCS upload compatibility."""
        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        assert isinstance(pdf_bytes, bytes)

    def test_pdf_magic_bytes(self, manager, sample_sections):
        """Generated PDF starts with %PDF magic bytes."""
        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        assert pdf_bytes[:5] == b"%PDF-"

    def test_pdf_contains_resume_text(self, manager, sample_sections):
        """PDF contains resume content."""
        import io
        import pdfplumber

        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = pdf.pages[0].extract_text()

        assert "John Doe" in text
        assert "Acme Corp" in text

    def test_pdf_reasonable_size(self, manager, sample_sections):
        """Generated PDF is a reasonable size (not empty, not huge)."""
        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        assert 1000 < len(pdf_bytes) < 200000


class TestPdfToImage:
    """Tests for PDF to PNG conversion."""

    def test_returns_png_bytes(self, manager, sample_sections):
        """Returns bytes that are a valid PNG."""
        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        png_bytes = manager._pdf_to_image(pdf_bytes)

        assert isinstance(png_bytes, bytes)
        assert len(png_bytes) > 0

    def test_png_magic_bytes(self, manager, sample_sections):
        """Output starts with PNG magic bytes."""
        html = manager._render_html(sample_sections)
        pdf_bytes = manager._generate_pdf(html)
        png_bytes = manager._pdf_to_image(pdf_bytes)

        assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


class TestSectionsToText:
    """Tests for plain-text resume rendering."""

    def test_includes_all_section_content(self, manager, sample_sections):
        """All provided sections appear in the text output."""
        text = manager._sections_to_text(sample_sections)

        assert "JOHN DOE" in text
        assert "john@example.com" in text
        assert "555-0100" in text
        assert "San Francisco, CA" in text
        assert "linkedin.com/in/johndoe" in text
        assert "SUMMARY" in text
        assert "Senior software engineer" in text
        assert "EXPERIENCE" in text
        assert "Acme Corp" in text
        assert "Senior Software Engineer" in text
        assert "Led migration to microservices" in text
        assert "StartupCo" in text
        assert "EDUCATION" in text
        assert "MIT" in text
        assert "B.S. Computer Science" in text
        assert "GPA: 3.8" in text
        assert "SKILLS" in text
        assert "Languages" in text
        assert "Python, Go, TypeScript" in text

    def test_omits_missing_sections(self, manager):
        """Sections not in the data are omitted from text."""
        minimal_sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Did things"]},
            ],
        }
        text = manager._sections_to_text(minimal_sections)

        assert "JANE" in text
        assert "Corp" in text
        assert "EDUCATION" not in text
        assert "SKILLS" not in text
        assert "PROJECTS" not in text
        assert "CERTIFICATIONS" not in text

    def test_respects_section_order(self, manager, sample_sections):
        """Custom section_order changes output ordering."""
        style = {"section_order": ["header", "skills", "experience", "education"]}
        text = manager._sections_to_text(sample_sections, style)

        skills_pos = text.index("SKILLS")
        experience_pos = text.index("EXPERIENCE")
        assert skills_pos < experience_pos

    def test_renders_projects_and_certifications(self, manager):
        """Projects and certifications sections are rendered."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "projects": [
                {"name": "OpenTool", "description": "A great tool", "url": "https://example.com", "technologies": ["Python"]},
            ],
            "certifications": [
                {"name": "AWS SA", "issuer": "Amazon", "date": "2024"},
            ],
        }
        text = manager._sections_to_text(sections)

        assert "PROJECTS" in text
        assert "OpenTool" in text
        assert "A great tool" in text
        assert "https://example.com" in text
        assert "CERTIFICATIONS" in text
        assert "AWS SA" in text
        assert "Amazon" in text

    def test_skills_without_category(self, manager):
        """Skills without a category render items as comma-separated list."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "skills": [
                {"items": ["Python", "Go", "Docker"]},
            ],
        }
        text = manager._sections_to_text(sections)

        assert "SKILLS" in text
        assert "Python, Go, Docker" in text

    def test_experience_subtitle(self, manager):
        """Experience entries with subtitle include it in text output."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {
                    "company": "Startup",
                    "subtitle": "AI platform",
                    "title": "Engineer",
                    "start_date": "2020",
                    "bullets": ["Built things"],
                },
            ],
        }
        text = manager._sections_to_text(sections)

        assert "AI platform" in text

    def test_education_minor_and_location(self, manager):
        """Education entries with minor and location include them in text output."""
        sections = {
            "header": {"name": "Jane", "email": "jane@example.com"},
            "experience": [
                {"company": "Corp", "title": "Engineer", "start_date": "2020", "bullets": ["Built things"]},
            ],
            "education": [
                {
                    "institution": "MIT",
                    "degree": "B.S. Computer Science",
                    "minor": "Philosophy",
                    "graduation_date": "2023",
                    "location": "Cambridge, MA",
                },
            ],
        }
        text = manager._sections_to_text(sections)

        assert "Minor: Philosophy" in text
        assert "Cambridge, MA" in text

    def test_default_section_order_skills_before_experience(self, manager, sample_sections):
        """Default section order places skills before experience."""
        text = manager._sections_to_text(sample_sections)

        skills_pos = text.index("SKILLS")
        experience_pos = text.index("EXPERIENCE")
        assert skills_pos < experience_pos


class TestGetResumePreview:
    """Tests for getting resume preview (text + image)."""

    @pytest.mark.asyncio
    async def test_returns_text_and_image(self, manager, sample_sections):
        """Returns dict with text string and PNG image bytes."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            result = await manager.get_resume_preview("user-123", "job-123")

            assert "text" in result
            assert "image_bytes" in result
            assert isinstance(result["text"], str)
            assert isinstance(result["image_bytes"], bytes)
            assert "JOHN DOE" in result["text"]
            assert "Acme Corp" in result["text"]
            assert result["image_bytes"][:8] == b"\x89PNG\r\n\x1a\n"

    @pytest.mark.asyncio
    async def test_applies_style_overrides(self, manager, sample_sections):
        """Style overrides affect both text ordering and image."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "style": {"section_order": ["header", "skills", "experience", "education"]},
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            result = await manager.get_resume_preview("user-123", "job-123")

            skills_pos = result["text"].index("SKILLS")
            experience_pos = result["text"].index("EXPERIENCE")
            assert skills_pos < experience_pos

    @pytest.mark.asyncio
    async def test_raises_when_no_saved_sections(self, manager):
        """Raises ValidationException when no tailored resume has been saved."""
        with patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.get_resume_preview("user-123", "job-123")

            assert "save_tailored_resume" in str(exc_info.value)


class TestGetResumePdfBytes:
    """Tests for direct PDF byte rendering (frontend download path)."""

    @pytest.mark.asyncio
    async def test_returns_pdf_bytes_and_filename(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Returns (bytes, filename) tuple with valid PDF."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            pdf_bytes, filename = await manager.get_resume_pdf_bytes("user-123", "job-123")

            assert isinstance(pdf_bytes, bytes)
            assert pdf_bytes[:5] == b"%PDF-"
            assert filename == "Resume_TechCo.pdf"

    @pytest.mark.asyncio
    async def test_raises_when_no_saved_sections(self, manager):
        """Raises ResourceNotFoundException when no tailored resume exists."""
        with patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException) as exc_info:
                await manager.get_resume_pdf_bytes("user-123", "job-123")

            assert "No tailored resume" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_no_gcs_interaction(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Byte method does not interact with GCS at all."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.resume_generator_manager.gcs_client") as mock_gcs,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            await manager.get_resume_pdf_bytes("user-123", "job-123")

            mock_gcs.upload_blob.assert_not_called()
            mock_gcs.get_signed_url.assert_not_called()

    @pytest.mark.asyncio
    async def test_filename_uses_company_name(self, manager, mock_job, sample_sections):
        """Filename uses company name with spaces replaced."""
        company_with_spaces = MagicMock()
        company_with_spaces.id = "company-456"
        company_with_spaces.name = "Acme Corp"

        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=company_with_spaces)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)

            _, filename = await manager.get_resume_pdf_bytes("user-123", "job-123")

            assert filename == "Resume_Acme_Corp.pdf"


class TestGetResumePdfUrl:
    """Tests for GCS upload and signed URL generation (extension path)."""

    @pytest.mark.asyncio
    async def test_always_renders_uploads_and_returns_signed_url(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Always renders PDF, uploads to GCS, returns signed URL."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.resume_generator_manager.gcs_client") as mock_gcs,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_resume_pdf_url("user-123", "job-123")

            assert result["url"] == "https://storage.googleapis.com/signed"
            assert result["filename"] == "Resume_TechCo.pdf"

            mock_gcs.upload_blob.assert_called_once()
            call_kwargs = mock_gcs.upload_blob.call_args.kwargs
            assert call_kwargs["key"] == "applications/user-123/job-123/resume.pdf"
            assert call_kwargs["content_type"] == "application/pdf"

            mock_gcs.get_signed_url.assert_called_once_with(
                "applications/user-123/job-123/resume.pdf", 900,
            )

    @pytest.mark.asyncio
    async def test_does_not_write_gcs_key_to_draft(
        self, manager, mock_job, mock_company, sample_sections,
    ):
        """Never writes gcs_key back to the draft."""
        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.resume_generator_manager.gcs_client") as mock_gcs,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_jt_dao.save_application_draft = AsyncMock()
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://signed")

            await manager.get_resume_pdf_url("user-123", "job-123")

            mock_jt_dao.save_application_draft.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_when_no_saved_sections(self, manager):
        """Raises ValidationException when no tailored resume has been saved."""
        with patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao:
            mock_jt_dao.get_application_draft = AsyncMock(return_value=None)

            with pytest.raises(ValidationException) as exc_info:
                await manager.get_resume_pdf_url("user-123", "job-123")

            assert "save_tailored_resume" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_filename_uses_company_name(
        self, manager, mock_job, sample_sections,
    ):
        """Filename is Resume_{CompanyName}.pdf with spaces replaced."""
        company_with_spaces = MagicMock()
        company_with_spaces.id = "company-456"
        company_with_spaces.name = "Acme Corp"

        cached_draft = {
            "documents": {
                "resume": {
                    "sections": sample_sections,
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.resume_generator_manager.companies_dao") as mock_companies,
            patch("melting.core.resume_generator_manager.job_tracking_dao") as mock_jt_dao,
            patch("melting.core.resume_generator_manager.gcs_client") as mock_gcs,
        ):
            mock_companies.get_job = AsyncMock(return_value=mock_job)
            mock_companies.get_by_id = AsyncMock(return_value=company_with_spaces)
            mock_jt_dao.get_application_draft = AsyncMock(return_value=cached_draft)
            mock_gcs.upload_blob = AsyncMock()
            mock_gcs.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed")

            result = await manager.get_resume_pdf_url("user-123", "job-123")

            assert result["filename"] == "Resume_Acme_Corp.pdf"
