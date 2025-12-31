"""Module tests for TemplateManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.outreach.template_manager import TemplateManager, ALLOWED_CATEGORIES
from melting.core.dao.models import Template
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


def create_mock_template(
    template_id: str = "template-123",
    name: str = "Cold Outreach",
    subject_template: str = "Hello {{contact.first_name}}",
    body_template: str = "Hi {{contact.first_name}}, I am interested in {{company.name}}.",
    category: str = "outreach",
    is_system: bool = False,
    user_id: str = "user-123",
    is_favorite: bool = False,
) -> Template:
    """Create a mock Template model object for testing"""
    now = datetime.now()
    return Template(
        id=template_id,
        name=name,
        subject_template=subject_template,
        body_template=body_template,
        category=category,
        is_system=is_system,
        is_favorite=is_favorite,
        user_id=user_id if not is_system else None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


class TestTemplateManagerGet:
    """Test get() functionality"""

    @pytest.mark.asyncio
    async def test_get_success(self):
        """Test getting template by ID"""
        manager = TemplateManager()
        mock_template = create_mock_template()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            result = await manager.get("template-123")

            assert result.id == "template-123"
            assert result.name == "Cold Outreach"

    @pytest.mark.asyncio
    async def test_get_not_found(self):
        """Test getting non-existent template raises ResourceNotFoundException"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.get("nonexistent")

    @pytest.mark.asyncio
    async def test_get_empty_id(self):
        """Test getting with empty ID raises ValidationException"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Template ID is required"):
            await manager.get("")


class TestTemplateManagerListByCategory:
    """Test list_by_category functionality"""

    @pytest.mark.asyncio
    async def test_list_by_category_all(self):
        """Test listing all templates"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=[
                create_mock_template(category="outreach"),
                create_mock_template(template_id="t-2", category="followup"),
            ])

            result = await manager.list_by_category()

            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_list_by_category_filtered(self):
        """Test listing templates filtered by category"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=[
                create_mock_template(category="outreach"),
            ])

            result = await manager.list_by_category(category="outreach")

            mock_dao.get_all_templates.assert_called_once_with("outreach")


class TestTemplateManagerListAllForUser:
    """Test list_all_for_user functionality"""

    @pytest.mark.asyncio
    async def test_list_all_for_user_success(self):
        """Test listing templates for a user"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=[
                create_mock_template(),
            ])
            mock_dao.get_system_templates = AsyncMock(return_value=[
                create_mock_template(template_id="sys-1", is_system=True),
            ])

            result = await manager.list_all_for_user("user-123")

            assert result["total_user"] == 1
            assert result["total_system"] == 1

    @pytest.mark.asyncio
    async def test_list_all_for_user_favorites_only(self):
        """Test listing only favorited templates"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=[
                create_mock_template(is_favorite=True),
                create_mock_template(template_id="t-2", is_favorite=False),
            ])
            mock_dao.get_system_templates = AsyncMock(return_value=[])

            result = await manager.list_all_for_user("user-123", favorites_only=True)

            assert result["total_user"] == 1


class TestTemplateManagerCreate:
    """Test create() functionality"""

    @pytest.mark.asyncio
    async def test_create_success(self):
        """Test creating a new template"""
        manager = TemplateManager()
        mock_template = create_mock_template()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])
            mock_dao.check_name_exists = AsyncMock(return_value=False)
            mock_dao.create_template = AsyncMock(return_value=mock_template)

            result = await manager.create(
                user_id="user-123",
                name="Cold Outreach",
                subject_template="Hello {{contact.first_name}}",
                body_template="Hi there",
            )

            assert result.name == "Cold Outreach"

    @pytest.mark.asyncio
    async def test_create_empty_name(self):
        """Test creating with empty name raises ValidationException"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="name is required"):
            await manager.create(
                user_id="user-123",
                name="",
                subject_template="Subject",
                body_template="Body",
            )

    @pytest.mark.asyncio
    async def test_create_empty_subject(self):
        """Test creating with empty subject raises ValidationException"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Subject template is required"):
            await manager.create(
                user_id="user-123",
                name="Test",
                subject_template="",
                body_template="Body",
            )

    @pytest.mark.asyncio
    async def test_create_empty_body(self):
        """Test creating with empty body raises ValidationException"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Body template is required"):
            await manager.create(
                user_id="user-123",
                name="Test",
                subject_template="Subject",
                body_template="",
            )

    @pytest.mark.asyncio
    async def test_create_invalid_category(self):
        """Test creating with invalid category raises ValidationException"""
        manager = TemplateManager()

        with patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])

            with pytest.raises(ValidationException, match="Invalid category"):
                await manager.create(
                    user_id="user-123",
                    name="Test",
                    subject_template="Subject",
                    body_template="Body",
                    category="invalid_category",
                )

    @pytest.mark.asyncio
    async def test_create_invalid_placeholders(self):
        """Test creating with invalid placeholders raises ValidationException"""
        manager = TemplateManager()

        with patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=["{{invalid}}"])

            with pytest.raises(ValidationException, match="Invalid placeholders"):
                await manager.create(
                    user_id="user-123",
                    name="Test",
                    subject_template="Hello {{invalid}}",
                    body_template="Body",
                )

    @pytest.mark.asyncio
    async def test_create_duplicate_name(self):
        """Test creating with duplicate name raises ValidationException"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])
            mock_dao.check_name_exists = AsyncMock(return_value=True)

            with pytest.raises(ValidationException, match="already exists"):
                await manager.create(
                    user_id="user-123",
                    name="Duplicate Name",
                    subject_template="Subject",
                    body_template="Body",
                )

    @pytest.mark.asyncio
    async def test_create_system_template_non_admin(self):
        """Test non-admin cannot create system template"""
        manager = TemplateManager()

        with pytest.raises(ValidationException, match="Only admins"):
            await manager.create(
                user_id="user-123",
                name="System Template",
                subject_template="Subject",
                body_template="Body",
                is_admin=False,
                create_as_system=True,
            )


class TestTemplateManagerUpdate:
    """Test update() functionality"""

    @pytest.mark.asyncio
    async def test_update_success(self):
        """Test updating a template"""
        manager = TemplateManager()
        mock_template = create_mock_template()
        updated_template = create_mock_template(name="Updated Name")

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])
            mock_dao.update_template = AsyncMock(return_value=updated_template)

            result = await manager.update(
                user_id="user-123",
                template_id="template-123",
                name="Updated Name",
            )

            assert result.name == "Updated Name"

    @pytest.mark.asyncio
    async def test_update_not_found(self):
        """Test updating non-existent template"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.update(
                    user_id="user-123",
                    template_id="nonexistent",
                    name="New Name",
                )

    @pytest.mark.asyncio
    async def test_update_wrong_user(self):
        """Test updating template belonging to different user"""
        manager = TemplateManager()
        mock_template = create_mock_template(user_id="other-user")

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.update(
                    user_id="user-123",
                    template_id="template-123",
                    name="New Name",
                )

    @pytest.mark.asyncio
    async def test_update_system_template_as_admin(self):
        """Test admin can update system template"""
        manager = TemplateManager()
        mock_template = create_mock_template(is_system=True)

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao, \
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer:

            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_renderer.find_invalid_placeholders = MagicMock(return_value=[])
            mock_dao.update_template = AsyncMock(return_value=mock_template)

            result = await manager.update(
                user_id="admin-123",
                template_id="template-123",
                is_admin=True,
                name="Updated System Template",
            )

            assert result is not None

    @pytest.mark.asyncio
    async def test_update_system_template_as_non_admin(self):
        """Test non-admin cannot update system template"""
        manager = TemplateManager()
        mock_template = create_mock_template(is_system=True)

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            with pytest.raises(ValidationException, match="Only admins"):
                await manager.update(
                    user_id="user-123",
                    template_id="template-123",
                    is_admin=False,
                    name="Try to Update",
                )


class TestTemplateManagerDeleteOrHide:
    """Test delete_or_hide functionality"""

    @pytest.mark.asyncio
    async def test_delete_user_template(self):
        """Test deleting a user template"""
        manager = TemplateManager()
        mock_template = create_mock_template()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.delete_template = AsyncMock(return_value=True)

            result = await manager.delete_or_hide("user-123", "template-123")

            assert result["action"] == "deleted"

    @pytest.mark.asyncio
    async def test_hide_system_template(self):
        """Test hiding a system template"""
        manager = TemplateManager()
        mock_template = create_mock_template(is_system=True)

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.set_user_hidden = AsyncMock()

            result = await manager.delete_or_hide("user-123", "template-123")

            assert result["action"] == "hidden"

    @pytest.mark.asyncio
    async def test_delete_wrong_user(self):
        """Test deleting template belonging to different user"""
        manager = TemplateManager()
        mock_template = create_mock_template(user_id="other-user")

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.delete_or_hide("user-123", "template-123")


class TestTemplateManagerDuplicate:
    """Test duplicate functionality"""

    @pytest.mark.asyncio
    async def test_duplicate_success(self):
        """Test duplicating a template"""
        manager = TemplateManager()
        mock_template = create_mock_template()
        duplicated_template = create_mock_template(
            template_id="new-template",
            name="Cold Outreach (Copy)",
        )

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.duplicate_template = AsyncMock(return_value=duplicated_template)

            result = await manager.duplicate("user-123", "template-123")

            assert result.id == "new-template"

    @pytest.mark.asyncio
    async def test_duplicate_not_found(self):
        """Test duplicating non-existent template"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.duplicate("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_duplicate_name_collision(self):
        """Test duplicate with name collision error"""
        manager = TemplateManager()
        mock_template = create_mock_template()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.duplicate_template = AsyncMock(return_value="NAME_COLLISION_ERROR")

            with pytest.raises(ValidationException, match="unique template name"):
                await manager.duplicate("user-123", "template-123")


class TestTemplateManagerToggleFavorite:
    """Test toggle_favorite functionality"""

    @pytest.mark.asyncio
    async def test_toggle_favorite_success(self):
        """Test toggling favorite status"""
        manager = TemplateManager()
        mock_template = create_mock_template()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.toggle_user_favorite = AsyncMock(return_value={"is_favorite": True})

            result = await manager.toggle_favorite("user-123", "template-123")

            assert result["is_favorite"] is True

    @pytest.mark.asyncio
    async def test_toggle_favorite_not_found(self):
        """Test toggling favorite for non-existent template"""
        manager = TemplateManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="not found"):
                await manager.toggle_favorite("user-123", "nonexistent")


class TestTemplateManagerGetCategories:
    """Test get_categories functionality"""

    def test_get_categories_returns_all(self):
        """Test getting all allowed categories"""
        manager = TemplateManager()

        result = manager.get_categories()

        assert result == list(ALLOWED_CATEGORIES)
        assert "outreach" in result
        assert "followup" in result
