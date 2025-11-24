"""Module tests for UsersDAO user context methods (resume, preferences)"""
import pytest
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_update_resume(test_user):
    """Test updating user resume data"""
    await users_dao.update_resume(
        user_id=test_user.id,
        resume_gcs_key="users/123/resume_abc.pdf",
        resume_gcs_bucket="test-bucket",
        resume_filename="my_resume.pdf",
        resume_size_bytes=12345,
        resume_text="John Doe - Software Engineer",
    )

    # Verify via get_resume_metadata
    metadata = await users_dao.get_resume_metadata(test_user.id)

    assert metadata is not None
    assert metadata["resume_gcs_key"] == "users/123/resume_abc.pdf"
    assert metadata["resume_gcs_bucket"] == "test-bucket"
    assert metadata["resume_filename"] == "my_resume.pdf"
    assert metadata["resume_size_bytes"] == 12345
    assert metadata["resume_uploaded_at"] is not None


@pytest.mark.asyncio
async def test_get_resume_metadata_no_resume(test_user):
    """Test getting resume metadata when user has no resume"""
    # First ensure no resume exists (delete if any)
    await users_dao.delete_resume(test_user.id)

    metadata = await users_dao.get_resume_metadata(test_user.id)
    assert metadata is None


@pytest.mark.asyncio
async def test_delete_resume(test_user):
    """Test deleting user resume"""
    # First add a resume
    await users_dao.update_resume(
        user_id=test_user.id,
        resume_gcs_key="users/123/resume_abc.pdf",
        resume_gcs_bucket="test-bucket",
        resume_filename="my_resume.pdf",
        resume_size_bytes=12345,
        resume_text="Test content",
    )

    # Verify it exists
    metadata = await users_dao.get_resume_metadata(test_user.id)
    assert metadata is not None

    # Delete
    await users_dao.delete_resume(test_user.id)

    # Verify it's gone
    metadata = await users_dao.get_resume_metadata(test_user.id)
    assert metadata is None


@pytest.mark.asyncio
async def test_update_preferences_first_time(test_user):
    """Test setting preferences for the first time"""
    prefs = await users_dao.update_preferences(
        user_id=test_user.id,
        preferences={"job_preferences": {"titles": ["Engineer"], "remote_only": True}}
    )

    assert prefs["job_preferences"]["titles"] == ["Engineer"]
    assert prefs["job_preferences"]["remote_only"] is True


@pytest.mark.asyncio
async def test_update_preferences_deep_merge(test_user):
    """Test that preferences are deep merged"""
    # Set initial preferences
    await users_dao.update_preferences(
        user_id=test_user.id,
        preferences={
            "job_preferences": {"titles": ["Engineer"], "salary_min": 100000},
            "email_preferences": {"tone": "professional"}
        }
    )

    # Update with partial data - should merge, not overwrite
    merged = await users_dao.update_preferences(
        user_id=test_user.id,
        preferences={
            "job_preferences": {"remote_only": True}  # Only adding remote_only
        }
    )

    # Original job_preferences should still exist
    assert merged["job_preferences"]["titles"] == ["Engineer"]
    assert merged["job_preferences"]["salary_min"] == 100000
    # New field should be added
    assert merged["job_preferences"]["remote_only"] is True
    # email_preferences should be preserved
    assert merged["email_preferences"]["tone"] == "professional"


@pytest.mark.asyncio
async def test_get_preferences_returns_dict(test_user):
    """Test that get_preferences returns a dict (possibly with existing data)"""
    prefs = await users_dao.get_preferences(test_user.id)
    assert isinstance(prefs, dict)


@pytest.mark.asyncio
async def test_get_user_context(test_user):
    """Test getting full user context"""
    # Set up resume and preferences
    await users_dao.update_resume(
        user_id=test_user.id,
        resume_gcs_key="users/123/resume.pdf",
        resume_gcs_bucket="test-bucket",
        resume_filename="resume.pdf",
        resume_size_bytes=1000,
        resume_text="John Doe - Engineer",
    )

    await users_dao.update_preferences(
        user_id=test_user.id,
        preferences={"job_preferences": {"remote_only": True}}
    )

    # Get context
    context = await users_dao.get_user_context(test_user.id)

    assert context["resume_text"] == "John Doe - Engineer"
    assert context["preferences"]["job_preferences"]["remote_only"] is True


@pytest.mark.asyncio
async def test_get_user_context_not_found():
    """Test getting context for non-existent user raises SystemOperationException"""
    from melting.core.exceptions import SystemOperationException

    fake_user_id = "00000000-0000-0000-0000-000000000000"

    # ValidationException inside DAO gets wrapped by _execute_query
    with pytest.raises(SystemOperationException, match="Failed to get user context"):
        await users_dao.get_user_context(fake_user_id)


class TestDeepMerge:
    """Test the _deep_merge helper method"""

    def test_deep_merge_simple(self):
        """Test merging flat dicts"""
        base = {"a": 1, "b": 2}
        update = {"b": 3, "c": 4}

        result = users_dao._deep_merge(base, update)

        assert result == {"a": 1, "b": 3, "c": 4}

    def test_deep_merge_nested(self):
        """Test merging nested dicts"""
        base = {
            "job": {"title": "Engineer", "level": "Senior"},
            "email": {"tone": "formal"}
        }
        update = {
            "job": {"salary": 150000}  # Should add to job, not replace
        }

        result = users_dao._deep_merge(base, update)

        assert result["job"]["title"] == "Engineer"
        assert result["job"]["level"] == "Senior"
        assert result["job"]["salary"] == 150000
        assert result["email"]["tone"] == "formal"

    def test_deep_merge_overwrite_value(self):
        """Test that update values overwrite base values"""
        base = {"settings": {"theme": "light", "font_size": 12}}
        update = {"settings": {"theme": "dark"}}

        result = users_dao._deep_merge(base, update)

        assert result["settings"]["theme"] == "dark"
        assert result["settings"]["font_size"] == 12

    def test_deep_merge_non_dict_values(self):
        """Test merging when update has non-dict value"""
        base = {"a": {"nested": "value"}}
        update = {"a": "replaced"}  # Non-dict replaces dict

        result = users_dao._deep_merge(base, update)

        assert result["a"] == "replaced"
