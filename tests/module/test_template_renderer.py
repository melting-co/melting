"""Module tests for TemplateRenderer"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.models import Template
from melting.core.outreach.template_renderer import template_renderer
from melting.core.exceptions import ResourceNotFoundException


def create_mock_template(
    template_id: str = "cold_outreach",
    subject_template: str = "Hello from {{user.name}}",
    body_template: str = "Hi {{contact.first_name}}, I'm reaching out about {{company.name}}.",
) -> Template:
    """Create a mock Template model object for testing"""
    now = datetime.now()
    return Template(
        id=template_id,
        name="Cold Outreach",
        subject_template=subject_template,
        body_template=body_template,
        category="outreach",
        is_system=True,
        is_favorite=False,
        user_id=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


class TestTemplateRendererSubstitution:
    """Tests for template variable substitution"""

    @pytest.mark.asyncio
    async def test_render_template(self):
        """Test template rendering with variable substitution"""
        mock_template = create_mock_template()

        mock_user = MagicMock()
        mock_user.username = "John Smith"

        mock_contact = {
            "first_name": "Jane",
            "last_name": "Doe",
            "company_id": "company-123"
        }

        mock_company = MagicMock()
        mock_company.name = "Acme Corp"

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:

            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_users.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await template_renderer.render_template(
                template_id="cold_outreach",
                user_id="user-123",
                contact_id="contact-123"
            )

            assert result["subject"] == "Hello from John Smith"
            assert "Jane" in result["body"]
            assert "Acme Corp" in result["body"]
            assert result["template_id"] == "cold_outreach"

    @pytest.mark.asyncio
    async def test_render_template_not_found(self):
        """Test rendering non-existent template raises error"""
        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await template_renderer.render_template(
                    template_id="nonexistent",
                    user_id="user-123"
                )


class TestTemplateRendererPreviewAndValidation:
    """Tests for template preview and validation"""

    @pytest.mark.asyncio
    async def test_preview_template_content_with_sample_data(self):
        """Test previewing template with sample data"""
        result = await template_renderer.preview_template_content(
            user_id="user-123",
            subject_template="Hello {{contact.first_name}}",
            body_template="You work at {{company.name}}",
            use_sample_data=True
        )

        assert "Jane" in result["subject"]  # Sample contact.first_name
        assert "Acme" in result["body"]  # Sample company.name

    def test_get_available_placeholders(self):
        """Test getting list of available placeholders"""
        placeholders = template_renderer.get_available_placeholders()

        assert len(placeholders) > 0
        # Check structure
        placeholder = placeholders[0]
        assert "key" in placeholder
        assert "description" in placeholder
        assert "sample_value" in placeholder
        assert "category" in placeholder
        # Check that key is in object.field format (without braces - frontend adds them)
        assert "." in placeholder["key"]
        assert not placeholder["key"].startswith("{{")

    def test_validate_template_placeholders_valid(self):
        """Test validating valid placeholders"""
        result = template_renderer.validate_template_placeholders(
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{user.name}} at {{company.name}}"
        )

        assert result["valid"] is True
        assert result["invalid_placeholders"] == []

    def test_validate_template_placeholders_invalid(self):
        """Test validating invalid placeholders"""
        result = template_renderer.validate_template_placeholders(
            subject_template="Hello {{invalid.field}}",
            body_template="Also {{wrong.placeholder}}"
        )

        assert result["valid"] is False
        assert "{{invalid.field}}" in result["invalid_placeholders"]
        assert "{{wrong.placeholder}}" in result["invalid_placeholders"]

    def test_sanitize_placeholder_value(self):
        """Test that placeholder values are sanitized"""
        # Test HTML escaping
        result = template_renderer._sanitize_placeholder_value("<script>alert('xss')</script>")
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

        # Test control character stripping (but keeps newlines/tabs)
        result = template_renderer._sanitize_placeholder_value("Hello\nWorld\tHere\x00")
        assert "Hello\nWorld\tHere" == result

    def test_find_invalid_placeholders(self):
        """Test finding invalid placeholders in template content"""
        # Valid placeholders
        invalid = template_renderer.find_invalid_placeholders("Hello {{contact.first_name}}")
        assert invalid == []

        # Invalid - non-existent placeholder
        invalid = template_renderer.find_invalid_placeholders("Hello {{invalid.field}}")
        assert "{{invalid.field}}" in invalid

        # Invalid - malformed format
        invalid = template_renderer.find_invalid_placeholders("Hello {{notdotted}}")
        assert "{{notdotted}}" in invalid
