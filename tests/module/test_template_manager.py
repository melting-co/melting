"""Module tests for TemplateManager and TemplateRenderer"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.templates.template_manager import TemplateManager
from melting.core.templates.template_renderer import TemplateRenderer
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestTemplateManager:
    """Tests for template management methods"""

    @pytest.mark.asyncio
    async def test_get_templates(self):
        """Test getting all templates"""
        manager = TemplateManager()

        mock_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "category": "outreach"},
            {"id": "follow_up_1", "name": "First Follow-up", "category": "followup"}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=mock_templates)

            result = await manager.get_templates()

            assert result == mock_templates
            mock_dao.get_all_templates.assert_called_once_with(None)

    @pytest.mark.asyncio
    async def test_get_templates_with_category(self):
        """Test getting templates filtered by category"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=[])

            await manager.get_templates(category="outreach")

            mock_dao.get_all_templates.assert_called_once_with("outreach")

    @pytest.mark.asyncio
    async def test_get_template(self):
        """Test getting a specific template"""
        manager = TemplateManager()

        mock_template = {
            "id": "cold_outreach",
            "name": "Cold Outreach",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Hi {{contact.first_name}}, I'm {{user.name}}."
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            result = await manager.get_template("cold_outreach")

            assert result == mock_template
            mock_dao.get_by_id.assert_called_once_with("cold_outreach")

    @pytest.mark.asyncio
    async def test_get_template_not_found(self):
        """Test getting non-existent template raises error"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_template("nonexistent")

    @pytest.mark.asyncio
    async def test_get_template_empty_id(self):
        """Test getting template with empty ID raises error"""
        manager = TemplateManager()

        with pytest.raises(ValidationException):
            await manager.get_template("")


class TestTemplateRenderer:
    """Tests for template rendering methods"""

    @pytest.mark.asyncio
    async def test_render_template(self):
        """Test template rendering with variable substitution"""
        renderer = TemplateRenderer()

        mock_template = {
            "id": "cold_outreach",
            "subject_template": "Hello from {{user.name}}",
            "body_template": "Hi {{contact.first_name}}, I'm reaching out about {{company.name}}."
        }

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

            result = await renderer.render_template(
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
        renderer = TemplateRenderer()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await renderer.render_template(
                    template_id="nonexistent",
                    user_id="user-123"
                )


class TestTemplateManagerUserTemplates:
    """Tests for user template management methods"""

    @pytest.mark.asyncio
    async def test_list_all_templates(self):
        """Test listing all templates (user + system)"""
        manager = TemplateManager()

        mock_user_templates = [
            {"id": "user-1", "name": "My Template", "is_system": False}
        ]
        mock_system_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "is_system": True}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=mock_user_templates)
            mock_dao.get_system_templates = AsyncMock(return_value=mock_system_templates)

            result = await manager.list_all_templates(user_id="user-123")

            assert result["user_templates"] == mock_user_templates
            assert result["system_templates"] == mock_system_templates
            assert result["total_user"] == 1
            assert result["total_system"] == 1

    @pytest.mark.asyncio
    async def test_list_all_templates_favorites_only(self):
        """Test listing only favorited templates"""
        manager = TemplateManager()

        mock_user_templates = [
            {"id": "user-1", "name": "Favorite", "is_favorite": True},
            {"id": "user-2", "name": "Not Favorite", "is_favorite": False}
        ]
        mock_system_templates = [
            {"id": "sys-1", "name": "Sys Fav", "is_favorite": True}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=mock_user_templates)
            mock_dao.get_system_templates = AsyncMock(return_value=mock_system_templates)

            result = await manager.list_all_templates(
                user_id="user-123",
                favorites_only=True
            )

            # Should only have favorites
            assert len(result["user_templates"]) == 1
            assert result["user_templates"][0]["name"] == "Favorite"

    @pytest.mark.asyncio
    async def test_create_user_template(self):
        """Test creating a user template"""
        manager = TemplateManager()

        mock_template = {
            "id": "new-template-id",
            "name": "My New Template",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Message body",
            "category": "outreach"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.check_name_exists = AsyncMock(return_value=False)
            mock_dao.create_template = AsyncMock(return_value=mock_template)

            result = await manager.create_user_template(
                user_id="user-123",
                name="My New Template",
                subject_template="Hello {{contact.first_name}}",
                body_template="Message body",
                category="outreach"
            )

            assert result == mock_template
            mock_dao.create_template.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_user_template_empty_name(self):
        """Test creating template with empty name raises error"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="name is required"):
            await manager.create_user_template(
                user_id="user-123",
                name="",
                subject_template="Subject",
                body_template="Body"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_invalid_category(self):
        """Test creating template with invalid category raises error"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Invalid category"):
            await manager.create_user_template(
                user_id="user-123",
                name="Template",
                subject_template="Subject",
                body_template="Body",
                category="invalid_category"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_invalid_placeholder(self):
        """Test creating template with invalid placeholder raises error"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Invalid placeholders"):
            await manager.create_user_template(
                user_id="user-123",
                name="Template",
                subject_template="Hello {{invalid.placeholder}}",
                body_template="Body"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_duplicate_name(self):
        """Test creating template with duplicate name raises error"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.check_name_exists = AsyncMock(return_value=True)

            with pytest.raises(ValidationException, match="already exists"):
                await manager.create_user_template(
                    user_id="user-123",
                    name="Existing Template",
                    subject_template="Subject",
                    body_template="Body"
                )

    @pytest.mark.asyncio
    async def test_update_user_template(self):
        """Test updating a user template"""
        manager = TemplateManager()

        mock_existing = {
            "id": "template-id",
            "user_id": "user-123",
            "is_system": False
        }
        mock_updated = {
            "id": "template-id",
            "name": "Updated Name",
            "subject_template": "Updated Subject"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_existing)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)

            result = await manager.update_user_template(
                user_id="user-123",
                template_id="template-id",
                name="Updated Name"
            )

            assert result == mock_updated

    @pytest.mark.asyncio
    async def test_update_system_template_requires_admin(self):
        """Test that updating system template requires admin"""
        manager = TemplateManager()

        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)

            with pytest.raises(ValidationException, match="Only admins"):
                await manager.update_user_template(
                    user_id="user-123",
                    template_id="system-id",
                    is_admin=False,
                    name="Hacked Name"
                )

    @pytest.mark.asyncio
    async def test_update_system_template_as_admin(self):
        """Test that admin can update system template"""
        manager = TemplateManager()

        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }
        mock_updated = {
            "id": "system-id",
            "name": "Updated System Template"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)

            result = await manager.update_user_template(
                user_id="admin-123",
                template_id="system-id",
                is_admin=True,
                name="Updated System Template"
            )

            assert result == mock_updated
            # Should call with user_id=None for system template
            mock_dao.update_template.assert_called_once()
            call_args = mock_dao.update_template.call_args
            assert call_args.kwargs["user_id"] is None

    @pytest.mark.asyncio
    async def test_delete_or_hide_user_template(self):
        """Test deleting a user template"""
        manager = TemplateManager()

        mock_template = {
            "id": "user-template",
            "user_id": "user-123",
            "is_system": False
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.delete_template = AsyncMock(return_value=True)

            result = await manager.delete_or_hide_template(
                user_id="user-123",
                template_id="user-template"
            )

            assert result["action"] == "deleted"
            assert result["template_id"] == "user-template"

    @pytest.mark.asyncio
    async def test_delete_or_hide_system_template(self):
        """Test hiding a system template"""
        manager = TemplateManager()

        mock_template = {
            "id": "system-template",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:
            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.set_hidden = AsyncMock(return_value={"is_hidden": True})

            result = await manager.delete_or_hide_template(
                user_id="user-123",
                template_id="system-template"
            )

            assert result["action"] == "hidden"
            mock_prefs.set_hidden.assert_called_once_with("user-123", "system-template", is_hidden=True)

    @pytest.mark.asyncio
    async def test_duplicate_template(self):
        """Test duplicating a template"""
        manager = TemplateManager()

        mock_source = {"id": "source-id", "name": "Original"}
        mock_duplicate = {"id": "new-id", "name": "Original (Copy)"}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_source)
            mock_dao.duplicate_template = AsyncMock(return_value=mock_duplicate)

            result = await manager.duplicate_template(
                user_id="user-123",
                template_id="source-id"
            )

            assert result == mock_duplicate

    @pytest.mark.asyncio
    async def test_duplicate_template_not_found(self):
        """Test duplicating non-existent template raises error"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.duplicate_template(
                    user_id="user-123",
                    template_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_toggle_template_favorite(self):
        """Test toggling template favorite status"""
        manager = TemplateManager()

        mock_template = {"id": "template-id"}
        mock_pref = {"is_favorite": True}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:
            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.toggle_favorite = AsyncMock(return_value=mock_pref)

            result = await manager.toggle_template_favorite(
                user_id="user-123",
                template_id="template-id"
            )

            assert result["is_favorite"] is True


class TestTemplateRendererPreviewAndValidation:
    """Tests for template preview and validation"""

    @pytest.mark.asyncio
    async def test_preview_template_content_with_sample_data(self):
        """Test previewing template with sample data"""
        renderer = TemplateRenderer()

        result = await renderer.preview_template_content(
            user_id="user-123",
            subject_template="Hello {{contact.first_name}}",
            body_template="You work at {{company.name}}",
            use_sample_data=True
        )

        assert "Jane" in result["subject"]  # Sample contact.first_name
        assert "Acme" in result["body"]  # Sample company.name

    def test_get_available_placeholders(self):
        """Test getting list of available placeholders"""
        renderer = TemplateRenderer()

        placeholders = renderer.get_available_placeholders()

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

    def test_get_template_categories(self):
        """Test getting list of allowed categories"""
        manager = TemplateManager()

        categories = manager.get_template_categories()

        assert "outreach" in categories
        assert "followup" in categories
        assert "thank_you" in categories
        assert "general" in categories

    def test_validate_template_placeholders_valid(self):
        """Test validating valid placeholders"""
        renderer = TemplateRenderer()

        result = renderer.validate_template_placeholders(
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{user.name}} at {{company.name}}"
        )

        assert result["valid"] is True
        assert result["invalid_placeholders"] == []

    def test_validate_template_placeholders_invalid(self):
        """Test validating invalid placeholders"""
        renderer = TemplateRenderer()

        result = renderer.validate_template_placeholders(
            subject_template="Hello {{invalid.field}}",
            body_template="Also {{wrong.placeholder}}"
        )

        assert result["valid"] is False
        assert "{{invalid.field}}" in result["invalid_placeholders"]
        assert "{{wrong.placeholder}}" in result["invalid_placeholders"]

    def test_sanitize_placeholder_value(self):
        """Test that placeholder values are sanitized"""
        renderer = TemplateRenderer()

        # Test HTML escaping
        result = renderer._sanitize_placeholder_value("<script>alert('xss')</script>")
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

        # Test control character stripping (but keeps newlines/tabs)
        result = renderer._sanitize_placeholder_value("Hello\nWorld\tHere\x00")
        assert "Hello\nWorld\tHere" == result
