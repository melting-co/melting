"""
Tests for OutreachTemplatesDAO - V2 Schema

Tests template CRUD with variable extraction.
V2 Design: All templates user-owned, automatic variable extraction.
"""
import pytest

from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao


class TestTemplateCreation:
    """Tests for creating templates."""

    @pytest.mark.asyncio
    async def test_create_template(self, test_user):
        """Create template with auto-extracted variables."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Initial Outreach",
            subject="Hi {{first_name}}",
            body="Hello {{first_name}},\n\nI saw you work at {{company_name}}...",
            channel="email",
            category="initial",
        )

        assert template is not None
        assert template.name == "Initial Outreach"
        assert template.channel == "email"
        assert template.category == "initial"
        # Variables auto-extracted
        assert "first_name" in template.variables
        assert "company_name" in template.variables
        assert template.times_used == 0

    @pytest.mark.asyncio
    async def test_create_template_no_subject(self, test_user):
        """Create template without subject (LinkedIn message)."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="LinkedIn Connection",
            body="Hi {{first_name}}, I'd love to connect!",
            channel="linkedin",
        )

        assert template.subject is None
        assert template.channel == "linkedin"

    @pytest.mark.asyncio
    async def test_create_template_no_variables(self, test_user):
        """Create template with no variables."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Generic Template",
            body="This is a generic message with no personalization.",
        )

        assert template.variables == []


class TestTemplateQueries:
    """Tests for querying templates."""

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_template):
        """Fetch template by UUID."""
        template = await outreach_templates_dao.get_by_id(test_template.id)

        assert template is not None
        assert template.id == test_template.id

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, clean_database):
        """Non-existent template returns None."""
        template = await outreach_templates_dao.get_by_id(
            "00000000-0000-0000-0000-000000000000"
        )
        assert template is None

    @pytest.mark.asyncio
    async def test_get_user_templates(self, test_user):
        """Get all templates for a user."""
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Template A",
            body="Body A",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Template B",
            body="Body B",
        )

        templates = await outreach_templates_dao.get_user_templates(
            user_id=test_user.id,
        )

        assert len(templates) == 2

    @pytest.mark.asyncio
    async def test_get_user_templates_with_filters(self, test_user):
        """Filter templates by channel and category."""
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Email Initial",
            body="Email body",
            channel="email",
            category="initial",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Email Follow-up",
            body="Follow-up body",
            channel="email",
            category="follow_up",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="LinkedIn",
            body="LinkedIn body",
            channel="linkedin",
            category="initial",
        )

        # Filter by channel
        email_templates = await outreach_templates_dao.get_user_templates(
            user_id=test_user.id,
            channel="email",
        )
        assert len(email_templates) == 2

        # Filter by category
        initial_templates = await outreach_templates_dao.get_user_templates(
            user_id=test_user.id,
            category="initial",
        )
        assert len(initial_templates) == 2

        # Filter by both
        email_initial = await outreach_templates_dao.get_user_templates(
            user_id=test_user.id,
            channel="email",
            category="initial",
        )
        assert len(email_initial) == 1

    @pytest.mark.asyncio
    async def test_get_user_templates_with_search(self, test_user):
        """Search templates by name."""
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Engineering Outreach",
            body="Body",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Sales Outreach",
            body="Body",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Follow-up",
            body="Body",
        )

        results = await outreach_templates_dao.get_user_templates(
            user_id=test_user.id,
            search="Outreach",
        )

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_get_by_category(self, test_user):
        """Get templates by category for sequence step selection."""
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Initial 1",
            body="Body",
            channel="email",
            category="initial",
        )
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Initial 2",
            body="Body",
            channel="email",
            category="initial",
        )

        templates = await outreach_templates_dao.get_by_category(
            user_id=test_user.id,
            category="initial",
            channel="email",
        )

        assert len(templates) == 2

    @pytest.mark.asyncio
    async def test_check_name_exists(self, test_user):
        """Check if template name already exists for user."""
        await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Unique Name",
            body="Body",
        )

        exists = await outreach_templates_dao.check_name_exists(
            user_id=test_user.id,
            name="Unique Name",
        )
        assert exists is True

        exists = await outreach_templates_dao.check_name_exists(
            user_id=test_user.id,
            name="Different Name",
        )
        assert exists is False


class TestTemplateUpdates:
    """Tests for updating templates."""

    @pytest.mark.asyncio
    async def test_update_template(self, test_template):
        """Update template fields."""
        updated = await outreach_templates_dao.update(
            template_id=test_template.id,
            user_id=test_template.user_id,
            name="Updated Name",
            subject="New subject {{first_name}}",
        )

        assert updated.name == "Updated Name"
        assert updated.subject == "New subject {{first_name}}"

    @pytest.mark.asyncio
    async def test_update_template_recalculates_variables(self, test_user):
        """Updating body/subject recalculates variables."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Test",
            body="Hi {{first_name}}",
        )
        assert "first_name" in template.variables
        assert "company_name" not in template.variables

        # Update body to include new variable
        updated = await outreach_templates_dao.update(
            template_id=template.id,
            user_id=test_user.id,
            body="Hi {{first_name}} at {{company_name}}",
        )

        assert "first_name" in updated.variables
        assert "company_name" in updated.variables

    @pytest.mark.asyncio
    async def test_update_template_wrong_user(self, test_template):
        """Update fails for wrong user."""
        updated = await outreach_templates_dao.update(
            template_id=test_template.id,
            user_id="00000000-0000-0000-0000-000000000000",
            name="Should Fail",
        )

        assert updated is None

    @pytest.mark.asyncio
    async def test_increment_usage(self, test_template):
        """Increment times_used counter."""
        assert test_template.times_used == 0

        await outreach_templates_dao.increment_usage(test_template.id)
        await outreach_templates_dao.increment_usage(test_template.id)

        template = await outreach_templates_dao.get_by_id(test_template.id)

        assert template.times_used == 2
        assert template.last_used_at is not None


class TestTemplateDeletion:
    """Tests for deleting templates."""

    @pytest.mark.asyncio
    async def test_delete_template(self, test_user):
        """Delete template."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="To Delete",
            body="Body",
        )

        result = await outreach_templates_dao.delete(
            template_id=template.id,
            user_id=test_user.id,
        )

        assert result is True

        # Verify deleted
        deleted = await outreach_templates_dao.get_by_id(template.id)
        assert deleted is None

    @pytest.mark.asyncio
    async def test_delete_template_wrong_user(self, test_template):
        """Delete fails for wrong user."""
        result = await outreach_templates_dao.delete(
            template_id=test_template.id,
            user_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is False


class TestTemplateDuplication:
    """Tests for duplicating templates."""

    @pytest.mark.asyncio
    async def test_duplicate_template(self, test_template):
        """Duplicate template with auto-generated name."""
        duplicate = await outreach_templates_dao.duplicate(
            template_id=test_template.id,
            user_id=test_template.user_id,
        )

        assert duplicate is not None
        assert duplicate.id != test_template.id
        assert duplicate.name == f"{test_template.name} (Copy)"
        assert duplicate.body == test_template.body
        assert duplicate.times_used == 0  # Reset counter

    @pytest.mark.asyncio
    async def test_duplicate_template_custom_name(self, test_template):
        """Duplicate template with custom name."""
        duplicate = await outreach_templates_dao.duplicate(
            template_id=test_template.id,
            user_id=test_template.user_id,
            new_name="Custom Name",
        )

        assert duplicate.name == "Custom Name"

    @pytest.mark.asyncio
    async def test_duplicate_template_not_found(self, test_user):
        """Duplicate non-existent template returns None."""
        duplicate = await outreach_templates_dao.duplicate(
            template_id="00000000-0000-0000-0000-000000000000",
            user_id=test_user.id,
        )

        assert duplicate is None

    @pytest.mark.asyncio
    async def test_duplicate_increments_copy_number(self, test_user):
        """Duplicate generates unique names with incrementing numbers."""
        original = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Original",
            body="Body",
        )

        # First copy
        copy1 = await outreach_templates_dao.duplicate(
            template_id=original.id,
            user_id=test_user.id,
        )
        assert copy1.name == "Original (Copy)"

        # Second copy
        copy2 = await outreach_templates_dao.duplicate(
            template_id=original.id,
            user_id=test_user.id,
        )
        assert copy2.name == "Original (Copy 2)"


class TestVariableExtraction:
    """Tests for {{variable}} extraction."""

    @pytest.mark.asyncio
    async def test_extract_variables_from_body(self, test_user):
        """Extract variables from body."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Test",
            body="Hi {{first_name}}, I work at {{sender_company}}.",
        )

        assert sorted(template.variables) == ["first_name", "sender_company"]

    @pytest.mark.asyncio
    async def test_extract_variables_from_subject(self, test_user):
        """Extract variables from subject."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Test",
            subject="{{first_name}}, quick question about {{company_name}}",
            body="Plain body",
        )

        assert "first_name" in template.variables
        assert "company_name" in template.variables

    @pytest.mark.asyncio
    async def test_extract_variables_deduplicates(self, test_user):
        """Same variable in subject and body counted once."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Test",
            subject="Hi {{first_name}}",
            body="Hello {{first_name}}, how are you?",
        )

        # Should appear only once
        assert template.variables.count("first_name") == 1

    @pytest.mark.asyncio
    async def test_extract_variables_sorted(self, test_user):
        """Variables returned in sorted order."""
        template = await outreach_templates_dao.create(
            user_id=test_user.id,
            name="Test",
            body="{{zebra}} {{apple}} {{mango}}",
        )

        assert template.variables == ["apple", "mango", "zebra"]
