"""
Tests for TemplateManager - V2

Tests template CRUD, duplication, and variable extraction.
V2 Design: All templates user-owned, no favorites/hidden, auto-extracted variables.

No external mocks needed - uses real test database.
"""
import pytest

from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao
from melting_v2.core.exceptions import ValidationException, ResourceNotFoundException


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture
def template_manager():
    """TemplateManager instance."""
    from melting_v2.core.template_manager import TemplateManager
    return TemplateManager()


# Fixtures: existing_template, second_user are in conftest.py


# =============================================================================
# TEMPLATE CRUD
# =============================================================================


class TestTemplateCreate:
    """Tests for template creation."""

    @pytest.mark.asyncio
    async def test_create_template(self, template_manager, test_user):
        """Create valid template with auto-extracted variables."""
        result = await template_manager.create_template(
            user_id=test_user.id,
            name="Cold Outreach",
            subject="Opportunity at {{company_name}}",
            body="Hi {{first_name}},\n\nI saw your work at {{company_name}}.",
            channel="email",
            category="initial",
        )

        assert result["name"] == "Cold Outreach"
        assert result["channel"] == "email"
        assert result["category"] == "initial"
        assert "first_name" in result["variables"]
        assert "company_name" in result["variables"]

    @pytest.mark.asyncio
    async def test_create_template_missing_name(self, template_manager, test_user):
        """Create without name raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await template_manager.create_template(
                user_id=test_user.id,
                name="",
                body="Some body text",
            )

        assert "name" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_create_template_missing_body(self, template_manager, test_user):
        """Create without body raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await template_manager.create_template(
                user_id=test_user.id,
                name="Test Template",
                body="",
            )

        assert "body" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_create_template_duplicate_name(self, template_manager, test_user, existing_template):
        """Create with existing name raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await template_manager.create_template(
                user_id=test_user.id,
                name="Existing Template",  # Same as fixture
                body="Different body",
            )

        assert "already exists" in str(exc_info.value).lower()


class TestTemplateGet:
    """Tests for template retrieval."""

    @pytest.mark.asyncio
    async def test_get_template_exists(self, template_manager, test_user, existing_template):
        """Get existing template returns template dict."""
        result = await template_manager.get_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )

        assert result is not None
        assert result["id"] == existing_template.id
        assert result["name"] == "Existing Template"

    @pytest.mark.asyncio
    async def test_get_template_not_found(self, template_manager, test_user):
        """Get non-existent template raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await template_manager.get_template(
                user_id=test_user.id,
                template_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_get_template_wrong_owner(self, template_manager, existing_template, second_user):
        """Get another user's template raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await template_manager.get_template(
                user_id=second_user.id,
                template_id=existing_template.id,
            )


class TestTemplateUpdate:
    """Tests for template updates."""

    @pytest.mark.asyncio
    async def test_update_template(self, template_manager, test_user, existing_template):
        """Update template fields and recalculate variables."""
        result = await template_manager.update_template(
            user_id=test_user.id,
            template_id=existing_template.id,
            name="Updated Name",
            body="New body with {{new_variable}}",
        )

        assert result["name"] == "Updated Name"
        assert "new_variable" in result["variables"]

    @pytest.mark.asyncio
    async def test_update_template_not_owner(self, template_manager, existing_template, second_user):
        """Update another user's template raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await template_manager.update_template(
                user_id=second_user.id,
                template_id=existing_template.id,
                name="Hacked Name",
            )


class TestTemplateDelete:
    """Tests for template deletion."""

    @pytest.mark.asyncio
    async def test_delete_template(self, template_manager, test_user, existing_template):
        """Delete own template returns True."""
        result = await template_manager.delete_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )

        assert result is True

        # Verify deleted
        template = await outreach_templates_dao.get_by_id(existing_template.id)
        assert template is None

    @pytest.mark.asyncio
    async def test_delete_template_not_owner(self, template_manager, existing_template, second_user):
        """Delete another user's template returns False."""
        result = await template_manager.delete_template(
            user_id=second_user.id,
            template_id=existing_template.id,
        )

        assert result is False

        # Verify still exists
        template = await outreach_templates_dao.get_by_id(existing_template.id)
        assert template is not None


# =============================================================================
# TEMPLATE LISTING
# =============================================================================


class TestTemplateListing:
    """Tests for template listing and filtering."""

    @pytest.mark.asyncio
    async def test_list_templates(self, template_manager, test_user):
        """List user's templates sorted by times_used DESC."""
        # Create templates with different usage counts
        t1 = await outreach_templates_dao.create(
            user_id=test_user.id, name="Template 1", body="body 1"
        )
        t2 = await outreach_templates_dao.create(
            user_id=test_user.id, name="Template 2", body="body 2"
        )
        # Increment usage on t2
        await outreach_templates_dao.increment_usage(t2.id)
        await outreach_templates_dao.increment_usage(t2.id)

        result = await template_manager.list_templates(user_id=test_user.id)

        assert len(result) == 2
        # t2 should be first (higher usage)
        assert result[0]["name"] == "Template 2"

    @pytest.mark.asyncio
    async def test_list_templates_by_channel(self, template_manager, test_user):
        """Filter templates by channel."""
        await outreach_templates_dao.create(
            user_id=test_user.id, name="Email Template", body="body", channel="email"
        )
        await outreach_templates_dao.create(
            user_id=test_user.id, name="LinkedIn Template", body="body", channel="linkedin"
        )

        result = await template_manager.list_templates(
            user_id=test_user.id,
            channel="linkedin",
        )

        assert len(result) == 1
        assert result[0]["name"] == "LinkedIn Template"

    @pytest.mark.asyncio
    async def test_list_templates_by_category(self, template_manager, test_user):
        """Filter templates by category."""
        await outreach_templates_dao.create(
            user_id=test_user.id, name="Initial", body="body", category="initial"
        )
        await outreach_templates_dao.create(
            user_id=test_user.id, name="Follow Up", body="body", category="follow_up"
        )

        result = await template_manager.list_templates(
            user_id=test_user.id,
            category="follow_up",
        )

        assert len(result) == 1
        assert result[0]["name"] == "Follow Up"

    @pytest.mark.asyncio
    async def test_list_templates_search(self, template_manager, test_user):
        """Search templates by name."""
        await outreach_templates_dao.create(
            user_id=test_user.id, name="Cold Outreach Email", body="body"
        )
        await outreach_templates_dao.create(
            user_id=test_user.id, name="Thank You Note", body="body"
        )

        result = await template_manager.list_templates(
            user_id=test_user.id,
            search="Outreach",
        )

        assert len(result) == 1
        assert result[0]["name"] == "Cold Outreach Email"


# =============================================================================
# TEMPLATE DUPLICATE
# =============================================================================


class TestTemplateDuplicate:
    """Tests for template duplication."""

    @pytest.mark.asyncio
    async def test_duplicate_template(self, template_manager, test_user, existing_template):
        """Duplicate with auto-generated name."""
        result = await template_manager.duplicate_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )

        assert result["name"] == "Existing Template (Copy)"
        assert result["id"] != existing_template.id
        assert result["body"] == existing_template.body

    @pytest.mark.asyncio
    async def test_duplicate_template_custom_name(self, template_manager, test_user, existing_template):
        """Duplicate with custom name."""
        result = await template_manager.duplicate_template(
            user_id=test_user.id,
            template_id=existing_template.id,
            new_name="My Custom Copy",
        )

        assert result["name"] == "My Custom Copy"

    @pytest.mark.asyncio
    async def test_duplicate_template_not_found(self, template_manager, test_user):
        """Duplicate non-existent template raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await template_manager.duplicate_template(
                user_id=test_user.id,
                template_id="00000000-0000-0000-0000-000000000000",
            )


# =============================================================================
# VARIABLE EXTRACTION
# =============================================================================


class TestVariableExtraction:
    """Tests for automatic variable extraction."""

    @pytest.mark.asyncio
    async def test_variables_extracted_from_body(self, template_manager, test_user):
        """Variables auto-extracted from body using {{variable}} pattern."""
        result = await template_manager.create_template(
            user_id=test_user.id,
            name="Test",
            body="Hi {{first_name}}, I'm {{sender_name}} from {{sender_company}}.",
        )

        assert sorted(result["variables"]) == ["first_name", "sender_company", "sender_name"]

    @pytest.mark.asyncio
    async def test_variables_extracted_from_subject(self, template_manager, test_user):
        """Variables from subject are included."""
        result = await template_manager.create_template(
            user_id=test_user.id,
            name="Test",
            subject="Re: {{job_title}} at {{company_name}}",
            body="Hi {{first_name}}",
        )

        variables = result["variables"]
        assert "job_title" in variables
        assert "company_name" in variables
        assert "first_name" in variables


# =============================================================================
# TEMPLATE RENDERING
# =============================================================================


class TestTemplateRender:
    """Tests for template rendering with variable substitution."""

    @pytest.mark.asyncio
    async def test_render_template(self, template_manager, test_user, test_contact, test_company):
        """Render saved template with real data."""
        # Create template with valid placeholders
        template = await template_manager.create_template(
            user_id=test_user.id,
            name="Outreach",
            subject="Hello {{contact.first_name}}",
            body="Hi {{contact.first_name}},\n\nI wanted to reach out about {{company.name}}.",
        )

        result = await template_manager.render_template(
            user_id=test_user.id,
            template_id=template["id"],
            contact_id=test_contact.id,
            company_id=test_company.id,
        )

        assert result["subject"] == "Hello Alice"
        assert "Alice" in result["body"]
        assert "Test Company" in result["body"]
        assert result["template_id"] == template["id"]

    @pytest.mark.asyncio
    async def test_render_template_increments_usage(self, template_manager, test_user, existing_template):
        """Rendering increments template usage counter."""
        # Check initial usage
        initial = await template_manager.get_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )
        assert initial["times_used"] == 0

        # Render template
        await template_manager.render_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )

        # Check usage incremented
        updated = await template_manager.get_template(
            user_id=test_user.id,
            template_id=existing_template.id,
        )
        assert updated["times_used"] == 1

    @pytest.mark.asyncio
    async def test_render_template_not_found(self, template_manager, test_user):
        """Render non-existent template raises ResourceNotFoundException."""
        from melting_v2.core.exceptions import ResourceNotFoundException

        with pytest.raises(ResourceNotFoundException):
            await template_manager.render_template(
                user_id=test_user.id,
                template_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_render_template_wrong_owner(self, template_manager, existing_template, second_user):
        """Render another user's template raises ResourceNotFoundException."""
        from melting_v2.core.exceptions import ResourceNotFoundException

        with pytest.raises(ResourceNotFoundException):
            await template_manager.render_template(
                user_id=second_user.id,
                template_id=existing_template.id,
            )


class TestTemplatePreview:
    """Tests for template preview without saving."""

    @pytest.mark.asyncio
    async def test_preview_template_with_sample_data(self, template_manager, test_user):
        """Preview uses sample data when requested."""
        result = await template_manager.preview_template(
            user_id=test_user.id,
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{company.name}}",
            use_sample_data=True,
        )

        assert result["subject"] == "Hello Jane"
        assert result["body"] == "From Acme Corp"

    @pytest.mark.asyncio
    async def test_preview_template_with_real_data(self, template_manager, test_user, test_contact):
        """Preview uses real contact data."""
        result = await template_manager.preview_template(
            user_id=test_user.id,
            subject_template="Hello {{contact.first_name}}",
            body_template="Your title: {{contact.title}}",
            contact_id=test_contact.id,
            use_sample_data=False,
        )

        assert result["subject"] == "Hello Alice"
        assert "Engineering Manager" in result["body"]


class TestPlaceholderValidation:
    """Tests for placeholder validation."""

    def test_validate_placeholders_valid(self, template_manager):
        """Valid placeholders pass validation."""
        result = template_manager.validate_placeholders(
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{user.name}} at {{company.name}}",
        )

        assert result["valid"] is True
        assert result["invalid_placeholders"] == []

    def test_validate_placeholders_invalid(self, template_manager):
        """Invalid placeholders are detected."""
        result = template_manager.validate_placeholders(
            subject_template="Hello {{invalid.field}}",
            body_template="Also {{wrong.placeholder}}",
        )

        assert result["valid"] is False
        assert "{{invalid.field}}" in result["invalid_placeholders"]
        assert "{{wrong.placeholder}}" in result["invalid_placeholders"]

    def test_get_available_placeholders(self, template_manager):
        """Get list of available placeholders for UI."""
        placeholders = template_manager.get_available_placeholders()

        assert len(placeholders) > 0

        # Check structure
        placeholder = placeholders[0]
        assert "key" in placeholder
        assert "description" in placeholder
        assert "sample_value" in placeholder
        assert "category" in placeholder

        # Check categories exist
        categories = {p["category"] for p in placeholders}
        assert "user" in categories
        assert "contact" in categories
        assert "company" in categories
        assert "job" in categories
