"""
Tests for TemplateRenderer - V2

Tests variable substitution, preview, validation.
Uses both unit tests (no DB) and integration tests (with DB for preview).
"""
import pytest
from unittest.mock import MagicMock

from melting.core.outreach.template_renderer import template_renderer, TemplateRenderer


# =============================================================================
# UNIT TESTS - No Database Required
# =============================================================================


class TestRender:
    """Tests for direct template rendering with variables."""

    @pytest.mark.asyncio
    async def test_render_simple_substitution(self):
        """Render substitutes {{variable.name}} placeholders."""
        variables = {
            "contact.first_name": "Jane",
            "company.name": "Acme Corp",
        }

        result = await template_renderer.render(
            template="Hi {{contact.first_name}}, I saw {{company.name}}.",
            variables=variables,
        )

        assert result == "Hi Jane, I saw Acme Corp."

    @pytest.mark.asyncio
    async def test_render_preserves_missing_placeholders(self):
        """Missing variables are preserved as-is."""
        variables = {"contact.first_name": "Jane"}

        result = await template_renderer.render(
            template="Hi {{contact.first_name}}, company: {{company.name}}.",
            variables=variables,
        )

        assert result == "Hi Jane, company: {{company.name}}."

    @pytest.mark.asyncio
    async def test_render_empty_template(self):
        """Empty template returns empty string."""
        result = await template_renderer.render(template="", variables={})
        assert result == ""

    @pytest.mark.asyncio
    async def test_render_no_placeholders(self):
        """Template without placeholders returned unchanged."""
        result = await template_renderer.render(
            template="Plain text without variables.",
            variables={},
        )
        assert result == "Plain text without variables."


class TestBuildVariablesFromData:
    """Tests for building template variables from model objects."""

    def test_build_variables_with_user(self):
        """Build variables from user model."""
        user = MagicMock()
        user.username = "john.doe"
        user.email = "john@example.com"
        user.first_name = "John"
        user.last_name = "Doe"

        user_context = {
            "first_name": "John",
            "last_name": "Doe",
            "gmail_email": "john@gmail.com",
        }

        variables = template_renderer.build_variables_from_data(
            user=user,
            user_context=user_context,
        )

        assert variables["user.name"] == "John Doe"
        assert variables["user.email"] == "john@example.com"
        assert variables["user.gmail_email"] == "john@gmail.com"

    def test_build_variables_with_contact(self):
        """Build variables from contact model."""
        contact = MagicMock()
        contact.first_name = "Jane"
        contact.last_name = "Smith"
        contact.email = "jane@company.com"
        contact.title = "Engineering Manager"
        contact.linkedin_url = "https://linkedin.com/in/janesmith"

        variables = template_renderer.build_variables_from_data(contact=contact)

        assert variables["contact.first_name"] == "Jane"
        assert variables["contact.last_name"] == "Smith"
        assert variables["contact.name"] == "Jane Smith"
        assert variables["contact.email"] == "jane@company.com"
        assert variables["contact.title"] == "Engineering Manager"
        assert variables["contact.linkedin"] == "https://linkedin.com/in/janesmith"

    def test_build_variables_with_company(self):
        """Build variables from company model."""
        company = MagicMock()
        company.name = "Acme Corp"
        company.website = "https://acme.com"
        company.industry = "Technology"
        company.company_size = "500-1000"
        company.location = "San Francisco, CA"
        company.description = "A leading tech company."

        variables = template_renderer.build_variables_from_data(company=company)

        assert variables["company.name"] == "Acme Corp"
        assert variables["company.website"] == "https://acme.com"
        assert variables["company.industry"] == "Technology"
        assert variables["company.size"] == "500-1000"
        assert variables["company.location"] == "San Francisco, CA"
        assert variables["company.description"] == "A leading tech company."

    def test_build_variables_with_job(self):
        """Build variables from job model."""
        job = MagicMock()
        job.title = "Senior Software Engineer"
        job.location = "Remote"
        job.seniority = "Senior"
        job.employment_type = "Full-time"

        variables = template_renderer.build_variables_from_data(job=job)

        assert variables["job.title"] == "Senior Software Engineer"
        assert variables["job.location"] == "Remote"
        assert variables["job.seniority"] == "Senior"
        assert variables["job.type"] == "Full-time"

    def test_build_variables_include_underscore_notation(self):
        """Include underscore-style keys when requested."""
        contact = MagicMock()
        contact.first_name = "Jane"
        contact.last_name = "Smith"
        contact.email = "jane@company.com"
        contact.title = "Manager"
        contact.linkedin_url = None

        company = MagicMock()
        company.name = "Acme"
        company.website = None
        company.industry = None
        company.company_size = None
        company.location = None
        company.description = None

        variables = template_renderer.build_variables_from_data(
            contact=contact,
            company=company,
            include_underscore_notation=True,
        )

        # Dot notation
        assert variables["contact.first_name"] == "Jane"
        assert variables["company.name"] == "Acme"

        # Underscore notation (for sequence templates)
        assert variables["contact_first_name"] == "Jane"
        assert variables["contact_last_name"] == "Smith"
        assert variables["company_name"] == "Acme"

    def test_build_variables_truncates_long_description(self):
        """Long company descriptions are truncated."""
        company = MagicMock()
        company.name = "Test"
        company.website = None
        company.industry = None
        company.company_size = None
        company.location = None
        company.description = "A" * 300  # 300 chars

        variables = template_renderer.build_variables_from_data(company=company)

        # Should be truncated to 200 chars + "..."
        assert len(variables["company.description"]) == 200
        assert variables["company.description"].endswith("...")


class TestValidation:
    """Tests for placeholder validation."""

    def test_get_available_placeholders(self):
        """Get list of available placeholders for UI."""
        placeholders = template_renderer.get_available_placeholders()

        assert len(placeholders) > 0

        # Check structure
        placeholder = placeholders[0]
        assert "key" in placeholder
        assert "description" in placeholder
        assert "sample_value" in placeholder
        assert "category" in placeholder

        # Key should be in object.field format
        assert "." in placeholder["key"]
        assert not placeholder["key"].startswith("{{")

    def test_validate_template_placeholders_valid(self):
        """Valid placeholders pass validation."""
        result = template_renderer.validate_template_placeholders(
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{user.name}} at {{company.name}}",
        )

        assert result["valid"] is True
        assert result["invalid_placeholders"] == []

    def test_validate_template_placeholders_invalid(self):
        """Invalid placeholders are detected."""
        result = template_renderer.validate_template_placeholders(
            subject_template="Hello {{invalid.field}}",
            body_template="Also {{wrong.placeholder}}",
        )

        assert result["valid"] is False
        assert "{{invalid.field}}" in result["invalid_placeholders"]
        assert "{{wrong.placeholder}}" in result["invalid_placeholders"]

    def test_find_invalid_placeholders_valid(self):
        """Valid placeholders return empty list."""
        invalid = template_renderer.find_invalid_placeholders(
            "Hello {{contact.first_name}}, from {{company.name}}"
        )
        assert invalid == []

    def test_find_invalid_placeholders_malformed(self):
        """Malformed placeholders are caught."""
        # Missing dot notation
        invalid = template_renderer.find_invalid_placeholders("Hello {{notdotted}}")
        assert "{{notdotted}}" in invalid

        # Unknown field
        invalid = template_renderer.find_invalid_placeholders("Hello {{fake.field}}")
        assert "{{fake.field}}" in invalid


class TestSanitization:
    """Tests for placeholder value sanitization."""

    def test_sanitize_html_escapes(self):
        """HTML is escaped to prevent XSS."""
        result = template_renderer._sanitize_placeholder_value(
            "<script>alert('xss')</script>"
        )
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

    def test_sanitize_keeps_newlines_and_tabs(self):
        """Newlines and tabs are preserved."""
        result = template_renderer._sanitize_placeholder_value("Hello\nWorld\tHere")
        assert result == "Hello\nWorld\tHere"

    def test_sanitize_removes_control_characters(self):
        """Control characters (except newline/tab) are removed."""
        result = template_renderer._sanitize_placeholder_value("Hello\x00World")
        assert result == "HelloWorld"


# =============================================================================
# INTEGRATION TESTS - Database Required
# =============================================================================


class TestPreviewWithSampleData:
    """Tests for preview with sample data (no DB needed)."""

    @pytest.mark.asyncio
    async def test_preview_with_sample_data(self):
        """Preview uses sample values from placeholder definitions."""
        result = await template_renderer.preview_template_content(
            user_id="user-123",
            subject_template="Hello {{contact.first_name}}",
            body_template="You work at {{company.name}}",
            use_sample_data=True,
        )

        # Sample values from PLACEHOLDER_DEFINITIONS
        assert result["subject"] == "Hello Jane"
        assert result["body"] == "You work at Acme Corp"

    @pytest.mark.asyncio
    async def test_preview_sample_data_all_placeholders(self):
        """All placeholder types work with sample data."""
        result = await template_renderer.preview_template_content(
            user_id="user-123",
            subject_template="{{user.name}} - {{job.title}} at {{company.name}}",
            body_template="Hi {{contact.first_name}},\n\nAbout the {{job.title}} role...",
            use_sample_data=True,
        )

        # Check all categories are substituted
        assert "Alex Johnson" in result["subject"]  # user.name sample
        assert "Senior Software Engineer" in result["subject"]  # job.title sample
        assert "Acme Corp" in result["subject"]  # company.name sample
        assert "Jane" in result["body"]  # contact.first_name sample


class TestPreviewWithRealData:
    """Tests for preview with real database data."""

    @pytest.mark.asyncio
    async def test_preview_with_contact(self, test_user, test_contact):
        """Preview uses real contact data."""
        result = await template_renderer.preview_template_content(
            user_id=test_user.id,
            subject_template="Hello {{contact.first_name}}",
            body_template="Hi {{contact.name}}, your title is {{contact.title}}.",
            contact_id=test_contact.id,
            use_sample_data=False,
        )

        assert result["subject"] == "Hello Alice"
        assert "Alice Smith" in result["body"]
        assert "Engineering Manager" in result["body"]

    @pytest.mark.asyncio
    async def test_preview_with_company(self, test_user, test_company):
        """Preview uses real company data."""
        result = await template_renderer.preview_template_content(
            user_id=test_user.id,
            subject_template="About {{company.name}}",
            body_template="{{company.name}} is in {{company.industry}}.",
            company_id=test_company.id,
            use_sample_data=False,
        )

        assert result["subject"] == f"About {test_company.name}"
        assert test_company.name in result["body"]
        assert "Technology" in result["body"]

    @pytest.mark.asyncio
    async def test_preview_with_job(self, test_user, test_job, test_company):
        """Preview uses real job data."""
        result = await template_renderer.preview_template_content(
            user_id=test_user.id,
            subject_template="About the {{job.title}} role",
            body_template="Location: {{job.location}}",
            company_id=test_company.id,
            job_id=test_job.id,
            use_sample_data=False,
        )

        assert result["subject"] == "About the Software Engineer role"
        assert "San Francisco" in result["body"]

    @pytest.mark.asyncio
    async def test_preview_derives_company_from_contact(self, test_user, test_contact, test_company):
        """Company is derived from contact if not provided."""
        result = await template_renderer.preview_template_content(
            user_id=test_user.id,
            subject_template="{{contact.first_name}} at {{company.name}}",
            body_template="The company website is {{company.website}}.",
            contact_id=test_contact.id,
            # company_id not provided - should be derived from contact
            use_sample_data=False,
        )

        assert result["subject"] == f"Alice at {test_company.name}"
        assert test_company.domain in result["body"]
