"""Module tests for TemplatesDAO"""

import pytest
from melting.core.dao.templates_dao import templates_dao


@pytest.mark.asyncio
async def test_get_template_by_id(clean_database):
    """Test getting template by ID"""
    # Templates are seeded by migration, so we need to insert test data
    # or use the seeded templates directly
    from melting.core.common.database import acquire_connection, release_connection

    # Insert a test template
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, name, description, subject_template, body_template, category, is_active)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (id) DO NOTHING
            """,
            "test_template",
            "Test Template",
            "A test template for unit tests",
            "Test Subject: {{user.name}}",
            "Hello {{contact.first_name}}, this is a test.",
            "test",
            True
        )
    finally:
        await release_connection(managed_conn)

    template = await templates_dao.get_by_id("test_template")

    assert template is not None
    assert template["id"] == "test_template"
    assert template["name"] == "Test Template"
    assert template["subject_template"] == "Test Subject: {{user.name}}"
    assert template["body_template"] == "Hello {{contact.first_name}}, this is a test."
    assert template["category"] == "test"
    assert template["is_active"] is True


@pytest.mark.asyncio
async def test_get_template_by_id_not_found(clean_database):
    """Test getting non-existent template returns None"""
    template = await templates_dao.get_by_id("nonexistent_template")
    assert template is None


@pytest.mark.asyncio
async def test_get_template_inactive_not_returned(clean_database):
    """Test that inactive templates are not returned"""
    from melting.core.common.database import acquire_connection, release_connection

    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, name, description, subject_template, body_template, category, is_active)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (id) DO NOTHING
            """,
            "inactive_template",
            "Inactive Template",
            "This template is inactive",
            "Subject",
            "Body",
            "test",
            False
        )
    finally:
        await release_connection(managed_conn)

    template = await templates_dao.get_by_id("inactive_template")
    assert template is None


@pytest.mark.asyncio
async def test_get_all_templates(clean_database):
    """Test getting all active templates"""
    from melting.core.common.database import acquire_connection, release_connection

    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        # Insert test templates
        await conn.execute(
            """
            INSERT INTO email_templates (id, name, description, subject_template, body_template, category, is_active)
            VALUES
                ('template_1', 'Template 1', 'First', 'Subject 1', 'Body 1', 'outreach', TRUE),
                ('template_2', 'Template 2', 'Second', 'Subject 2', 'Body 2', 'followup', TRUE),
                ('template_3', 'Template 3', 'Third (inactive)', 'Subject 3', 'Body 3', 'outreach', FALSE)
            ON CONFLICT (id) DO NOTHING
            """
        )
    finally:
        await release_connection(managed_conn)

    templates = await templates_dao.get_all_templates()

    # Should get at least our 2 active templates
    assert len(templates) >= 2

    # Verify only active templates returned
    template_ids = [t["id"] for t in templates]
    assert "template_1" in template_ids
    assert "template_2" in template_ids
    assert "template_3" not in template_ids  # Inactive


@pytest.mark.asyncio
async def test_get_all_templates_by_category(clean_database):
    """Test filtering templates by category"""
    from melting.core.common.database import acquire_connection, release_connection

    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, name, description, subject_template, body_template, category, is_active)
            VALUES
                ('outreach_1', 'Outreach 1', 'First outreach', 'Subject', 'Body', 'outreach', TRUE),
                ('outreach_2', 'Outreach 2', 'Second outreach', 'Subject', 'Body', 'outreach', TRUE),
                ('followup_1', 'Followup 1', 'First followup', 'Subject', 'Body', 'followup', TRUE)
            ON CONFLICT (id) DO NOTHING
            """
        )
    finally:
        await release_connection(managed_conn)

    # Get only outreach templates
    outreach_templates = await templates_dao.get_all_templates(category="outreach")

    # Should have at least our 2 outreach templates
    assert len(outreach_templates) >= 2

    # All should be outreach category
    for template in outreach_templates:
        assert template["category"] == "outreach"


@pytest.mark.asyncio
async def test_get_all_templates_empty_category(clean_database):
    """Test getting templates with non-existent category returns empty"""
    templates = await templates_dao.get_all_templates(category="nonexistent_category")
    assert templates == []
