"""Module tests for TemplateRepository"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.repositories.templates import template_repository, ALLOWED_CATEGORIES
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestTemplateRepositoryRetrieval:
    """Tests for template retrieval methods"""

    @pytest.mark.asyncio
    async def test_get_template(self):
        """Test getting a specific template"""
        mock_template = {
            "id": "cold_outreach",
            "name": "Cold Outreach",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Hi {{contact.first_name}}, I'm {{user.name}}."
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            result = await template_repository.get("cold_outreach")

            assert result == mock_template
            mock_dao.get_by_id.assert_called_once_with("cold_outreach")

    @pytest.mark.asyncio
    async def test_get_template_not_found(self):
        """Test getting non-existent template raises error"""
        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await template_repository.get("nonexistent")

    @pytest.mark.asyncio
    async def test_get_template_empty_id(self):
        """Test getting template with empty ID raises error"""
        with pytest.raises(ValidationException):
            await template_repository.get("")

    @pytest.mark.asyncio
    async def test_list_by_category(self):
        """Test getting templates by category"""
        mock_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "category": "outreach"},
            {"id": "intro", "name": "Introduction", "category": "outreach"}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=mock_templates)

            result = await template_repository.list_by_category(category="outreach")

            assert result == mock_templates
            mock_dao.get_all_templates.assert_called_once_with("outreach")

    @pytest.mark.asyncio
    async def test_list_all_for_user(self):
        """Test listing all templates (user + system)"""
        mock_user_templates = [
            {"id": "user-1", "name": "My Template", "is_system": False}
        ]
        mock_system_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "is_system": True}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=mock_user_templates)
            mock_dao.get_system_templates = AsyncMock(return_value=mock_system_templates)

            result = await template_repository.list_all_for_user(user_id="user-123")

            assert result["user_templates"] == mock_user_templates
            assert result["system_templates"] == mock_system_templates
            assert result["total_user"] == 1
            assert result["total_system"] == 1

    @pytest.mark.asyncio
    async def test_list_all_for_user_favorites_only(self):
        """Test listing only favorited templates"""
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

            result = await template_repository.list_all_for_user(
                user_id="user-123",
                favorites_only=True
            )

            # Should only have favorites
            assert len(result["user_templates"]) == 1
            assert result["user_templates"][0]["name"] == "Favorite"


class TestTemplateRepositoryCreation:
    """Tests for template creation methods"""

    @pytest.mark.asyncio
    async def test_create_template(self):
        """Test creating a user template"""
        mock_template = {
            "id": "new-template-id",
            "name": "My New Template",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Message body",
            "category": "outreach"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.check_name_exists = AsyncMock(return_value=False)
            mock_dao.create_template = AsyncMock(return_value=mock_template)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])

            result = await template_repository.create(
                user_id="user-123",
                name="My New Template",
                subject_template="Hello {{contact.first_name}}",
                body_template="Message body",
                category="outreach"
            )

            assert result == mock_template
            mock_dao.create_template.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_template_empty_name(self):
        """Test creating template with empty name raises error"""
        with pytest.raises(ValidationException, match="name is required"):
            await template_repository.create(
                user_id="user-123",
                name="",
                subject_template="Subject",
                body_template="Body"
            )

    @pytest.mark.asyncio
    async def test_create_template_invalid_category(self):
        """Test creating template with invalid category raises error"""
        with pytest.raises(ValidationException, match="Invalid category"):
            await template_repository.create(
                user_id="user-123",
                name="Template",
                subject_template="Subject",
                body_template="Body",
                category="invalid_category"
            )

    @pytest.mark.asyncio
    async def test_create_template_invalid_placeholder(self):
        """Test creating template with invalid placeholder raises error"""
        with patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:
            mock_renderer.find_invalid_placeholders = MagicMock(
                return_value=["{{invalid.placeholder}}"]
            )

            with pytest.raises(ValidationException, match="Invalid placeholders"):
                await template_repository.create(
                    user_id="user-123",
                    name="Template",
                    subject_template="Hello {{invalid.placeholder}}",
                    body_template="Body"
                )

    @pytest.mark.asyncio
    async def test_create_template_duplicate_name(self):
        """Test creating template with duplicate name raises error"""
        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.check_name_exists = AsyncMock(return_value=True)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])

            with pytest.raises(ValidationException, match="already exists"):
                await template_repository.create(
                    user_id="user-123",
                    name="Existing Template",
                    subject_template="Subject",
                    body_template="Body"
                )


class TestTemplateRepositoryUpdate:
    """Tests for template update methods"""

    @pytest.mark.asyncio
    async def test_update_template(self):
        """Test updating a user template"""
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

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.get_by_id = AsyncMock(return_value=mock_existing)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])

            result = await template_repository.update(
                user_id="user-123",
                template_id="template-id",
                name="Updated Name"
            )

            assert result == mock_updated

    @pytest.mark.asyncio
    async def test_update_system_template_requires_admin(self):
        """Test that updating system template requires admin"""
        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)

            with pytest.raises(ValidationException, match="Only admins"):
                await template_repository.update(
                    user_id="user-123",
                    template_id="system-id",
                    is_admin=False,
                    name="Hacked Name"
                )

    @pytest.mark.asyncio
    async def test_update_system_template_as_admin(self):
        """Test that admin can update system template"""
        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }
        mock_updated = {
            "id": "system-id",
            "name": "Updated System Template"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])

            result = await template_repository.update(
                user_id="admin-123",
                template_id="system-id",
                is_admin=True,
                name="Updated System Template"
            )

            assert result == mock_updated
            call_kwargs = mock_dao.update_template.call_args.kwargs
            assert call_kwargs["user_id"] is None


class TestTemplateRepositoryDeleteAndDuplicate:
    """Tests for template deletion, hiding, and duplication"""

    @pytest.mark.asyncio
    async def test_delete_user_template(self):
        """Test deleting a user template"""
        mock_template = {
            "id": "user-template",
            "user_id": "user-123",
            "is_system": False
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.delete_template = AsyncMock(return_value=True)

            result = await template_repository.delete_or_hide(
                user_id="user-123",
                template_id="user-template"
            )

            assert result["action"] == "deleted"
            assert result["template_id"] == "user-template"

    @pytest.mark.asyncio
    async def test_hide_system_template(self):
        """Test hiding a system template"""
        mock_template = {
            "id": "system-template",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:

            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.set_hidden = AsyncMock(return_value={"is_hidden": True})

            result = await template_repository.delete_or_hide(
                user_id="user-123",
                template_id="system-template"
            )

            assert result["action"] == "hidden"
            mock_prefs.set_hidden.assert_called_once_with("user-123", "system-template", is_hidden=True)

    @pytest.mark.asyncio
    async def test_duplicate_template(self):
        """Test duplicating a template"""
        mock_source = {"id": "source-id", "name": "Original"}
        mock_duplicate = {"id": "new-id", "name": "Original (Copy)"}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_source)
            mock_dao.duplicate_template = AsyncMock(return_value=mock_duplicate)

            result = await template_repository.duplicate(
                user_id="user-123",
                template_id="source-id"
            )

            assert result == mock_duplicate

    @pytest.mark.asyncio
    async def test_duplicate_template_not_found(self):
        """Test duplicating non-existent template raises error"""
        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await template_repository.duplicate(
                    user_id="user-123",
                    template_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_toggle_favorite(self):
        """Test toggling template favorite status"""
        mock_template = {"id": "template-id"}
        mock_pref = {"is_favorite": True}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:

            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.toggle_favorite = AsyncMock(return_value=mock_pref)

            result = await template_repository.toggle_favorite(
                user_id="user-123",
                template_id="template-id"
            )

            assert result["is_favorite"] is True


class TestTemplateRepositoryCategories:
    """Tests for template category management"""

    def test_get_categories(self):
        """Test getting list of allowed categories"""
        categories = template_repository.get_categories()

        assert "outreach" in categories
        assert "followup" in categories
        assert "thank_you" in categories
        assert "general" in categories
