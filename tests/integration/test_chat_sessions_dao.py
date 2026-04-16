"""
Tests for ChatSessionsDAO

Tests chat session CRUD, user scoping, and status filtering.
"""
import pytest

from melting.core.dao.chat_sessions_dao import chat_sessions_dao


class TestChatSessionCreate:
    """Tests for creating chat sessions."""

    @pytest.mark.asyncio
    async def test_create_session_minimal(self, test_user):
        """Create session with required fields only."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id,
            model="claude-sonnet-4-6",
        )

        assert session.id is not None
        assert session.user_id == test_user.id
        assert session.model == "claude-sonnet-4-6"
        assert session.title is None
        assert session.status == "active"
        assert session.created_at is not None

    @pytest.mark.asyncio
    async def test_create_session_with_title(self, test_user):
        """Create session with optional title."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id,
            model="claude-sonnet-4-6",
            title="Find engineering jobs",
        )

        assert session.title == "Find engineering jobs"

    @pytest.mark.asyncio
    async def test_create_returns_chat_session_model(self, test_user):
        """Create returns a ChatSession model instance."""
        from melting.core.agent.models import ChatSession

        session = await chat_sessions_dao.create(
            user_id=test_user.id,
            model="claude-sonnet-4-6",
        )

        assert isinstance(session, ChatSession)


class TestChatSessionGetById:
    """Tests for fetching chat sessions by ID."""

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_user):
        """Fetch session by ID for correct user."""
        created = await chat_sessions_dao.create(
            user_id=test_user.id,
            model="claude-sonnet-4-6",
            title="Test session",
        )

        fetched = await chat_sessions_dao.get_by_id(created.id, test_user.id)

        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.title == "Test session"

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, test_user):
        """Non-existent session returns None."""
        result = await chat_sessions_dao.get_by_id(
            "00000000-0000-0000-0000-000000000000", test_user.id
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_id_wrong_user_returns_none(self, test_user, second_user):
        """Session owned by another user returns None."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id,
            model="claude-sonnet-4-6",
        )

        result = await chat_sessions_dao.get_by_id(session.id, second_user.id)

        assert result is None


class TestChatSessionListByUser:
    """Tests for listing chat sessions."""

    @pytest.mark.asyncio
    async def test_list_by_user_returns_own_sessions(self, test_user):
        """List returns only sessions for the requesting user."""
        await chat_sessions_dao.create(user_id=test_user.id, model="claude-sonnet-4-6")
        await chat_sessions_dao.create(user_id=test_user.id, model="claude-sonnet-4-6")

        sessions = await chat_sessions_dao.list_by_user(test_user.id)

        assert len(sessions) == 2
        for s in sessions:
            assert s.user_id == test_user.id

    @pytest.mark.asyncio
    async def test_list_by_user_excludes_other_users(self, test_user, second_user):
        """List does not include sessions from other users."""
        await chat_sessions_dao.create(user_id=test_user.id, model="claude-sonnet-4-6")
        await chat_sessions_dao.create(user_id=second_user.id, model="claude-sonnet-4-6")

        sessions = await chat_sessions_dao.list_by_user(test_user.id)

        assert len(sessions) == 1

    @pytest.mark.asyncio
    async def test_list_by_user_ordered_by_updated_at_desc(self, test_user):
        """Sessions are returned newest-updated first."""
        first = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6", title="First"
        )
        second = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6", title="Second"
        )

        sessions = await chat_sessions_dao.list_by_user(test_user.id)

        # Most recently created (second) should appear first since updated_at tracks creation
        assert sessions[0].id == second.id
        assert sessions[1].id == first.id

    @pytest.mark.asyncio
    async def test_list_by_user_filter_by_status(self, test_user):
        """Filter sessions by status."""
        active = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        archived = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        await chat_sessions_dao.update(archived.id, test_user.id, status="archived")

        active_sessions = await chat_sessions_dao.list_by_user(test_user.id, status="active")

        assert len(active_sessions) == 1
        assert active_sessions[0].id == active.id

    @pytest.mark.asyncio
    async def test_list_by_user_empty(self, test_user):
        """Returns empty list when no sessions exist."""
        sessions = await chat_sessions_dao.list_by_user(test_user.id)

        assert sessions == []

    @pytest.mark.asyncio
    async def test_list_by_user_limit_and_offset(self, test_user):
        """Limit and offset pagination works."""
        for _ in range(5):
            await chat_sessions_dao.create(user_id=test_user.id, model="claude-sonnet-4-6")

        page1 = await chat_sessions_dao.list_by_user(test_user.id, limit=3, offset=0)
        page2 = await chat_sessions_dao.list_by_user(test_user.id, limit=3, offset=3)

        assert len(page1) == 3
        assert len(page2) == 2


class TestChatSessionUpdate:
    """Tests for updating chat sessions."""

    @pytest.mark.asyncio
    async def test_update_title(self, test_user):
        """Update session title."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6", title="Old title"
        )

        updated = await chat_sessions_dao.update(session.id, test_user.id, title="New title")

        assert updated.title == "New title"
        assert updated.id == session.id

    @pytest.mark.asyncio
    async def test_update_status(self, test_user):
        """Update session status."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        updated = await chat_sessions_dao.update(session.id, test_user.id, status="archived")

        assert updated.status == "archived"

    @pytest.mark.asyncio
    async def test_update_ma_fields(self, test_user):
        """Update ma_agent_id and ma_session_id."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        updated = await chat_sessions_dao.update(
            session.id,
            test_user.id,
            ma_agent_id="agent-123",
            ma_session_id="session-456",
        )

        assert updated.ma_agent_id == "agent-123"
        assert updated.ma_session_id == "session-456"

    @pytest.mark.asyncio
    async def test_update_no_fields_returns_session(self, test_user):
        """Update with no valid fields returns the session unchanged."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6", title="Unchanged"
        )

        result = await chat_sessions_dao.update(session.id, test_user.id)

        assert result is not None
        assert result.title == "Unchanged"

    @pytest.mark.asyncio
    async def test_update_unknown_fields_ignored(self, test_user):
        """Unknown fields not in allowlist are silently ignored."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6", title="Original"
        )

        result = await chat_sessions_dao.update(
            session.id, test_user.id, nonexistent_field="value", title="Updated"
        )

        assert result.title == "Updated"


class TestChatSessionDelete:
    """Tests for deleting chat sessions."""

    @pytest.mark.asyncio
    async def test_delete_session(self, test_user):
        """Deleted session is no longer retrievable."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        await chat_sessions_dao.delete(session.id, test_user.id)

        result = await chat_sessions_dao.get_by_id(session.id, test_user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_wrong_user_does_nothing(self, test_user, second_user):
        """Deleting another user's session has no effect."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        await chat_sessions_dao.delete(session.id, second_user.id)

        result = await chat_sessions_dao.get_by_id(session.id, test_user.id)
        assert result is not None
