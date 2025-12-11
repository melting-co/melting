"""Module tests for UserTemplatePreferencesDAO"""

import pytest
import uuid
from melting.core.dao.user_template_preferences_dao import user_template_preferences_dao


@pytest.fixture
async def test_user_and_template(clean_database):
    """Create a test user and template for preference tests"""
    from melting.core.infrastructure.database import acquire_connection, release_connection

    user_id = str(uuid.uuid4())
    template_id = f"test_template_{uuid.uuid4().hex[:8]}"

    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        # Create user
        await conn.execute(
            """
            INSERT INTO users (id, username, email, password_hash)
            VALUES ($1, $2, $3, $4)
            """,
            user_id, f"pref_test_user_{uuid.uuid4().hex[:8]}", f"pref_test_{uuid.uuid4().hex[:8]}@example.com", "hashed_password"
        )
        # Create template
        await conn.execute(
            """
            INSERT INTO email_templates (id, user_id, name, subject_template, body_template, category, is_active)
            VALUES ($1, NULL, $2, $3, $4, $5, TRUE)
            """,
            template_id, "Test Template for Prefs", "Subject", "Body", "outreach"
        )
    finally:
        await release_connection(managed_conn)

    return {"user_id": user_id, "template_id": template_id}


@pytest.mark.asyncio
async def test_get_preference_not_set(clean_database, test_user_and_template):
    """Test getting preference when not set returns None"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    pref = await user_template_preferences_dao.get_preference(user_id, template_id)
    assert pref is None


@pytest.mark.asyncio
async def test_upsert_preference_create(clean_database, test_user_and_template):
    """Test creating a new preference"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    pref = await user_template_preferences_dao.upsert_preference(
        user_id=user_id,
        template_id=template_id,
        is_favorite=True,
        is_hidden=False
    )

    assert pref is not None
    assert pref["user_id"] == user_id
    assert pref["template_id"] == template_id
    assert pref["is_favorite"] is True
    assert pref["is_hidden"] is False


@pytest.mark.asyncio
async def test_upsert_preference_update(clean_database, test_user_and_template):
    """Test updating an existing preference"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Create initial preference
    await user_template_preferences_dao.upsert_preference(
        user_id=user_id,
        template_id=template_id,
        is_favorite=False,
        is_hidden=False
    )

    # Update it
    pref = await user_template_preferences_dao.upsert_preference(
        user_id=user_id,
        template_id=template_id,
        is_favorite=True
    )

    assert pref["is_favorite"] is True
    assert pref["is_hidden"] is False  # Unchanged


@pytest.mark.asyncio
async def test_toggle_favorite_on(clean_database, test_user_and_template):
    """Test toggling favorite on (when not set)"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    pref = await user_template_preferences_dao.toggle_favorite(user_id, template_id)

    assert pref["is_favorite"] is True


@pytest.mark.asyncio
async def test_toggle_favorite_off(clean_database, test_user_and_template):
    """Test toggling favorite off (when already on)"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Set favorite on
    await user_template_preferences_dao.toggle_favorite(user_id, template_id)

    # Toggle off
    pref = await user_template_preferences_dao.toggle_favorite(user_id, template_id)

    assert pref["is_favorite"] is False


@pytest.mark.asyncio
async def test_toggle_favorite_multiple_times(clean_database, test_user_and_template):
    """Test toggling favorite multiple times"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Toggle on
    pref1 = await user_template_preferences_dao.toggle_favorite(user_id, template_id)
    assert pref1["is_favorite"] is True

    # Toggle off
    pref2 = await user_template_preferences_dao.toggle_favorite(user_id, template_id)
    assert pref2["is_favorite"] is False

    # Toggle on again
    pref3 = await user_template_preferences_dao.toggle_favorite(user_id, template_id)
    assert pref3["is_favorite"] is True


@pytest.mark.asyncio
async def test_set_hidden(clean_database, test_user_and_template):
    """Test setting hidden status"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    pref = await user_template_preferences_dao.set_hidden(user_id, template_id, is_hidden=True)

    assert pref["is_hidden"] is True


@pytest.mark.asyncio
async def test_set_hidden_false(clean_database, test_user_and_template):
    """Test unsetting hidden status"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Set hidden
    await user_template_preferences_dao.set_hidden(user_id, template_id, is_hidden=True)

    # Unset hidden
    pref = await user_template_preferences_dao.set_hidden(user_id, template_id, is_hidden=False)

    assert pref["is_hidden"] is False


@pytest.mark.asyncio
async def test_get_user_favorites(clean_database, test_user_and_template):
    """Test getting list of user's favorite template IDs"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Create another template
    from melting.core.infrastructure.database import acquire_connection, release_connection

    template_id_2 = f"test_template_2_{uuid.uuid4().hex[:8]}"
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO email_templates (id, user_id, name, subject_template, body_template, category, is_active)
            VALUES ($1, NULL, $2, $3, $4, $5, TRUE)
            """,
            template_id_2, "Test Template 2", "Subject", "Body", "outreach"
        )
    finally:
        await release_connection(managed_conn)

    # Favorite both templates
    await user_template_preferences_dao.toggle_favorite(user_id, template_id)
    await user_template_preferences_dao.toggle_favorite(user_id, template_id_2)

    favorites = await user_template_preferences_dao.get_user_favorites(user_id)

    assert template_id in favorites
    assert template_id_2 in favorites


@pytest.mark.asyncio
async def test_get_user_favorites_empty(clean_database, test_user_and_template):
    """Test getting favorites when none set"""
    user_id = test_user_and_template["user_id"]

    favorites = await user_template_preferences_dao.get_user_favorites(user_id)

    assert favorites == []


@pytest.mark.asyncio
async def test_get_user_hidden(clean_database, test_user_and_template):
    """Test getting list of user's hidden template IDs"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Hide the template
    await user_template_preferences_dao.set_hidden(user_id, template_id, is_hidden=True)

    hidden = await user_template_preferences_dao.get_user_hidden(user_id)

    assert template_id in hidden


@pytest.mark.asyncio
async def test_get_user_hidden_empty(clean_database, test_user_and_template):
    """Test getting hidden when none set"""
    user_id = test_user_and_template["user_id"]

    hidden = await user_template_preferences_dao.get_user_hidden(user_id)

    assert hidden == []


@pytest.mark.asyncio
async def test_delete_preference(clean_database, test_user_and_template):
    """Test deleting a preference"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Create preference
    await user_template_preferences_dao.upsert_preference(
        user_id=user_id,
        template_id=template_id,
        is_favorite=True
    )

    # Delete it
    deleted = await user_template_preferences_dao.delete_preference(user_id, template_id)
    assert deleted is True

    # Should be gone
    pref = await user_template_preferences_dao.get_preference(user_id, template_id)
    assert pref is None


@pytest.mark.asyncio
async def test_delete_preference_not_exists(clean_database, test_user_and_template):
    """Test deleting non-existent preference returns False"""
    user_id = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    deleted = await user_template_preferences_dao.delete_preference(user_id, template_id)
    assert deleted is False


@pytest.mark.asyncio
async def test_preference_isolation_between_users(clean_database, test_user_and_template):
    """Test that preferences are isolated between users"""
    from melting.core.infrastructure.database import acquire_connection, release_connection

    user_id_1 = test_user_and_template["user_id"]
    template_id = test_user_and_template["template_id"]

    # Create second user
    user_id_2 = str(uuid.uuid4())
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute(
            """
            INSERT INTO users (id, username, email, password_hash)
            VALUES ($1, $2, $3, $4)
            """,
            user_id_2, f"user2_{uuid.uuid4().hex[:8]}", f"user2_{uuid.uuid4().hex[:8]}@example.com", "hashed_password"
        )
    finally:
        await release_connection(managed_conn)

    # User 1 favorites the template
    await user_template_preferences_dao.toggle_favorite(user_id_1, template_id)

    # User 2 should not have it as favorite
    favorites_1 = await user_template_preferences_dao.get_user_favorites(user_id_1)
    favorites_2 = await user_template_preferences_dao.get_user_favorites(user_id_2)

    assert template_id in favorites_1
    assert template_id not in favorites_2
