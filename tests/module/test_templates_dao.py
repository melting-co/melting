"""Module tests for TemplatesDAO"""

import pytest
from melting.core.dao.templates_dao import templates_dao


@pytest.mark.asyncio
async def test_get_template_by_id(clean_database):
    """Test getting template by ID"""
    # Templates are seeded by migration, so we need to insert test data
    # or use the seeded templates directly
    from melting.core.infrastructure.database import acquire_connection, release_connection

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
    from melting.core.infrastructure.database import acquire_connection, release_connection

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
    from melting.core.infrastructure.database import acquire_connection, release_connection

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
    from melting.core.infrastructure.database import acquire_connection, release_connection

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


# ============================================
# USER TEMPLATE CRUD TESTS
# ============================================

@pytest.fixture
async def test_user(clean_database):
    """Create a test user for template tests"""
    from melting.core.infrastructure.database import acquire_connection, release_connection
    import uuid

    user_id = str(uuid.uuid4())
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO users (id, username, email, password_hash)
            VALUES ($1, $2, $3, $4)
            """,
            user_id, "template_test_user", "template_test@example.com", "hashed_password"
        )
    finally:
        await release_connection(managed_conn)

    return user_id


@pytest.mark.asyncio
async def test_create_template(clean_database, test_user):
    """Test creating a user template"""
    template = await templates_dao.create_template(
        user_id=test_user,
        name="My Custom Template",
        subject_template="Hello {{contact.first_name}}",
        body_template="This is my custom template body.",
        description="A custom template",
        category="outreach"
    )

    assert template is not None
    assert template["name"] == "My Custom Template"
    assert template["subject_template"] == "Hello {{contact.first_name}}"
    assert template["body_template"] == "This is my custom template body."
    assert template["category"] == "outreach"
    assert template["user_id"] == test_user
    assert template["is_system"] is False
    assert template["is_favorite"] is False
    assert "id" in template
    assert "created_at" in template
    assert "updated_at" in template


@pytest.mark.asyncio
async def test_get_user_templates(clean_database, test_user):
    """Test getting user's own templates"""
    # Create test templates
    await templates_dao.create_template(
        user_id=test_user,
        name="User Template 1",
        subject_template="Subject 1",
        body_template="Body 1",
        category="outreach"
    )
    await templates_dao.create_template(
        user_id=test_user,
        name="User Template 2",
        subject_template="Subject 2",
        body_template="Body 2",
        category="followup"
    )

    templates = await templates_dao.get_user_templates(user_id=test_user)

    assert len(templates) >= 2
    template_names = [t["name"] for t in templates]
    assert "User Template 1" in template_names
    assert "User Template 2" in template_names

    # All should belong to user
    for t in templates:
        assert t["user_id"] == test_user
        assert t["is_system"] is False


@pytest.mark.asyncio
async def test_get_user_templates_with_category_filter(clean_database, test_user):
    """Test filtering user templates by category"""
    await templates_dao.create_template(
        user_id=test_user,
        name="Outreach Template",
        subject_template="Subject",
        body_template="Body",
        category="outreach"
    )
    await templates_dao.create_template(
        user_id=test_user,
        name="Followup Template",
        subject_template="Subject",
        body_template="Body",
        category="followup"
    )

    outreach_templates = await templates_dao.get_user_templates(
        user_id=test_user,
        category="outreach"
    )

    for t in outreach_templates:
        assert t["category"] == "outreach"


@pytest.mark.asyncio
async def test_get_user_templates_with_search(clean_database, test_user):
    """Test searching user templates"""
    await templates_dao.create_template(
        user_id=test_user,
        name="Sales Outreach",
        subject_template="Subject",
        body_template="Body",
        description="For sales team",
        category="outreach"
    )
    await templates_dao.create_template(
        user_id=test_user,
        name="Engineering Follow-up",
        subject_template="Subject",
        body_template="Body",
        description="For engineering roles",
        category="followup"
    )

    # Search by name
    results = await templates_dao.get_user_templates(
        user_id=test_user,
        search="Sales"
    )
    assert len(results) >= 1
    assert any("Sales" in t["name"] for t in results)

    # Search by description
    results = await templates_dao.get_user_templates(
        user_id=test_user,
        search="engineering"
    )
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_get_system_templates(clean_database, test_user):
    """Test getting system templates (excluding hidden)"""
    from melting.core.infrastructure.database import acquire_connection, release_connection

    # Insert a system template
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, user_id, name, subject_template, body_template, category, is_active)
            VALUES ($1, NULL, $2, $3, $4, $5, TRUE)
            ON CONFLICT (id) DO NOTHING
            """,
            "system_test_template",
            "System Test Template",
            "System Subject",
            "System Body",
            "outreach"
        )
    finally:
        await release_connection(managed_conn)

    templates = await templates_dao.get_system_templates(user_id=test_user)

    assert len(templates) >= 1
    # All should be system templates
    for t in templates:
        assert t["is_system"] is True


@pytest.mark.asyncio
async def test_check_name_exists(clean_database, test_user):
    """Test checking if template name exists"""
    await templates_dao.create_template(
        user_id=test_user,
        name="Unique Template Name",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    # Should exist
    exists = await templates_dao.check_name_exists(test_user, "Unique Template Name")
    assert exists is True

    # Should not exist
    exists = await templates_dao.check_name_exists(test_user, "Nonexistent Name")
    assert exists is False


@pytest.mark.asyncio
async def test_get_user_template_names(clean_database, test_user):
    """Test getting all template names for a user"""
    await templates_dao.create_template(
        user_id=test_user,
        name="Template A",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )
    await templates_dao.create_template(
        user_id=test_user,
        name="Template B",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    names = await templates_dao.get_user_template_names(test_user)

    assert "Template A" in names
    assert "Template B" in names


@pytest.mark.asyncio
async def test_update_template(clean_database, test_user):
    """Test updating a user template"""
    template = await templates_dao.create_template(
        user_id=test_user,
        name="Original Name",
        subject_template="Original Subject",
        body_template="Original Body",
        category="general"
    )

    updated = await templates_dao.update_template(
        template_id=template["id"],
        user_id=test_user,
        name="Updated Name",
        subject_template="Updated Subject"
    )

    assert updated is not None
    assert updated["name"] == "Updated Name"
    assert updated["subject_template"] == "Updated Subject"
    assert updated["body_template"] == "Original Body"  # Unchanged


@pytest.mark.asyncio
async def test_update_template_wrong_user(clean_database, test_user):
    """Test that updating another user's template fails"""
    import uuid

    template = await templates_dao.create_template(
        user_id=test_user,
        name="My Template",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    # Try to update with different user_id (must be valid UUID format)
    different_user_id = str(uuid.uuid4())
    updated = await templates_dao.update_template(
        template_id=template["id"],
        user_id=different_user_id,
        name="Hacked Name"
    )

    assert updated is None


@pytest.mark.asyncio
async def test_delete_template(clean_database, test_user):
    """Test deleting (soft delete) a user template"""
    template = await templates_dao.create_template(
        user_id=test_user,
        name="Template To Delete",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    # Delete it
    deleted = await templates_dao.delete_template(template["id"], test_user)
    assert deleted is True

    # Should no longer be found
    found = await templates_dao.get_by_id(template["id"])
    assert found is None


@pytest.mark.asyncio
async def test_delete_template_wrong_user(clean_database, test_user):
    """Test that deleting another user's template fails"""
    import uuid

    template = await templates_dao.create_template(
        user_id=test_user,
        name="My Template",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    # Try to delete with different user_id (must be valid UUID format)
    different_user_id = str(uuid.uuid4())
    deleted = await templates_dao.delete_template(template["id"], different_user_id)
    assert deleted is False

    # Should still exist
    found = await templates_dao.get_by_id(template["id"])
    assert found is not None


@pytest.mark.asyncio
async def test_duplicate_template(clean_database, test_user):
    """Test duplicating a template"""
    original = await templates_dao.create_template(
        user_id=test_user,
        name="Original Template",
        subject_template="Original Subject",
        body_template="Original Body",
        description="Original description",
        category="outreach"
    )

    duplicate = await templates_dao.duplicate_template(
        template_id=original["id"],
        user_id=test_user
    )

    assert duplicate is not None
    assert duplicate["id"] != original["id"]
    assert duplicate["name"] == "Original Template (Copy)"
    assert duplicate["subject_template"] == original["subject_template"]
    assert duplicate["body_template"] == original["body_template"]
    assert duplicate["user_id"] == test_user


@pytest.mark.asyncio
async def test_duplicate_template_with_custom_name(clean_database, test_user):
    """Test duplicating a template with custom name"""
    original = await templates_dao.create_template(
        user_id=test_user,
        name="Original Template",
        subject_template="Subject",
        body_template="Body",
        category="outreach"
    )

    duplicate = await templates_dao.duplicate_template(
        template_id=original["id"],
        user_id=test_user,
        new_name="My Custom Duplicate"
    )

    assert duplicate is not None
    assert duplicate["name"] == "My Custom Duplicate"


@pytest.mark.asyncio
async def test_duplicate_template_name_collision(clean_database, test_user):
    """Test duplicating when name already exists"""
    original = await templates_dao.create_template(
        user_id=test_user,
        name="Template",
        subject_template="Subject",
        body_template="Body",
        category="outreach"
    )

    # Create a template with the expected copy name
    await templates_dao.create_template(
        user_id=test_user,
        name="Template (Copy)",
        subject_template="Subject",
        body_template="Body",
        category="outreach"
    )

    # Duplicate should get "(Copy 2)"
    duplicate = await templates_dao.duplicate_template(
        template_id=original["id"],
        user_id=test_user
    )

    assert duplicate is not None
    assert duplicate["name"] == "Template (Copy 2)"


@pytest.mark.asyncio
async def test_duplicate_nonexistent_template(clean_database, test_user):
    """Test duplicating a non-existent template returns None"""
    result = await templates_dao.duplicate_template(
        template_id="nonexistent-id",
        user_id=test_user
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_by_id_includes_is_system(clean_database, test_user):
    """Test that get_by_id includes is_system flag"""
    # User template
    user_template = await templates_dao.create_template(
        user_id=test_user,
        name="User Template",
        subject_template="Subject",
        body_template="Body",
        category="general"
    )

    found = await templates_dao.get_by_id(user_template["id"])
    assert found["is_system"] is False

    # System template
    from melting.core.infrastructure.database import acquire_connection, release_connection

    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, user_id, name, subject_template, body_template, category, is_active)
            VALUES ($1, NULL, $2, $3, $4, $5, TRUE)
            ON CONFLICT (id) DO NOTHING
            """,
            "system_template_is_system_test",
            "System Template",
            "Subject",
            "Body",
            "outreach"
        )
    finally:
        await release_connection(managed_conn)

    found = await templates_dao.get_by_id("system_template_is_system_test")
    assert found["is_system"] is True
