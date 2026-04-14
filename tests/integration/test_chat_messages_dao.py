"""
Tests for ChatMessagesDAO

Tests chat message creation, JSONB fields, and session/run scoping.
"""
import pytest

from melting.core.dao.chat_messages_dao import chat_messages_dao
from melting.core.dao.chat_sessions_dao import chat_sessions_dao


class TestChatMessageCreate:
    """Tests for creating chat messages."""

    @pytest.mark.asyncio
    async def test_create_user_message(self, test_user):
        """Create a plain user message."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        message = await chat_messages_dao.create(
            session_id=session.id,
            role="user",
            content="What jobs are available?",
        )

        assert message.id is not None
        assert message.session_id == session.id
        assert message.role == "user"
        assert message.content == "What jobs are available?"
        assert not message.tool_calls  # NULL from DB → {} via jsonb_to_dict validator
        assert message.agent_run_id is None
        assert message.created_at is not None

    @pytest.mark.asyncio
    async def test_create_assistant_message_with_tokens(self, test_user):
        """Create assistant message with token usage."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        message = await chat_messages_dao.create(
            session_id=session.id,
            role="assistant",
            content="Here are some jobs...",
            model="claude-sonnet-4-6",
            input_tokens=100,
            output_tokens=250,
            cost_cents=0.05,
        )

        assert message.model == "claude-sonnet-4-6"
        assert message.input_tokens == 100
        assert message.output_tokens == 250

    @pytest.mark.asyncio
    async def test_create_message_with_tool_calls(self, test_user):
        """Create message with tool_calls JSONB."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        tool_calls = [{"id": "t1", "name": "search_jobs", "input": {"query": "python"}, "builtin": False}]

        message = await chat_messages_dao.create(
            session_id=session.id,
            role="assistant",
            tool_calls=tool_calls,
        )

        assert message.tool_calls is not None
        assert message.tool_calls[0]["name"] == "search_jobs"

    @pytest.mark.asyncio
    async def test_create_message_with_tool_results(self, test_user):
        """Create message with tool_results JSONB."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        tool_results = [{"id": "t1", "summary": "Found 3 jobs"}]

        message = await chat_messages_dao.create(
            session_id=session.id,
            role="user",
            tool_results=tool_results,
        )

        assert message.tool_results is not None
        assert len(message.tool_results) == 1
        assert message.tool_results[0]["summary"] == "Found 3 jobs"

    @pytest.mark.asyncio
    async def test_create_message_with_agent_run_id(self, test_user):
        """Create message linked to an agent run."""
        from melting.core.dao.agent_runs_dao import agent_runs_dao

        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="chat",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
            session_id=session.id,
        )

        message = await chat_messages_dao.create(
            session_id=session.id,
            role="assistant",
            content="Processing...",
            agent_run_id=run.id,
        )

        assert message.agent_run_id == run.id


class TestChatMessageListBySession:
    """Tests for listing messages by session."""

    @pytest.mark.asyncio
    async def test_list_by_session_ordered_asc(self, test_user):
        """Messages are returned in creation order (ASC)."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        m1 = await chat_messages_dao.create(
            session_id=session.id, role="user", content="First"
        )
        m2 = await chat_messages_dao.create(
            session_id=session.id, role="assistant", content="Second"
        )
        m3 = await chat_messages_dao.create(
            session_id=session.id, role="user", content="Third"
        )

        messages = await chat_messages_dao.list_by_session(session.id)

        assert len(messages) == 3
        assert messages[0].id == m1.id
        assert messages[1].id == m2.id
        assert messages[2].id == m3.id

    @pytest.mark.asyncio
    async def test_list_by_session_empty(self, test_user):
        """Returns empty list for session with no messages."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        messages = await chat_messages_dao.list_by_session(session.id)

        assert messages == []

    @pytest.mark.asyncio
    async def test_list_by_session_limit_and_offset(self, test_user):
        """Limit and offset pagination works."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        for i in range(5):
            await chat_messages_dao.create(
                session_id=session.id, role="user", content=f"Message {i}"
            )

        page1 = await chat_messages_dao.list_by_session(session.id, limit=3, offset=0)
        page2 = await chat_messages_dao.list_by_session(session.id, limit=3, offset=3)

        assert len(page1) == 3
        assert len(page2) == 2

    @pytest.mark.asyncio
    async def test_list_by_session_isolates_sessions(self, test_user):
        """Messages from other sessions are not returned."""
        session1 = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        session2 = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        await chat_messages_dao.create(session_id=session1.id, role="user", content="S1")
        await chat_messages_dao.create(session_id=session2.id, role="user", content="S2")

        messages = await chat_messages_dao.list_by_session(session1.id)

        assert len(messages) == 1
        assert messages[0].content == "S1"


class TestChatMessageListByRun:
    """Tests for listing messages by agent run."""

    @pytest.mark.asyncio
    async def test_list_by_run(self, test_user):
        """Messages linked to a run are returned in order."""
        from melting.core.dao.agent_runs_dao import agent_runs_dao

        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="chat",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
            session_id=session.id,
        )

        m1 = await chat_messages_dao.create(
            session_id=session.id, role="user", content="Q", agent_run_id=run.id
        )
        m2 = await chat_messages_dao.create(
            session_id=session.id, role="assistant", content="A", agent_run_id=run.id
        )
        # Message not linked to run
        await chat_messages_dao.create(
            session_id=session.id, role="user", content="Other"
        )

        messages = await chat_messages_dao.list_by_run(run.id)

        assert len(messages) == 2
        assert messages[0].id == m1.id
        assert messages[1].id == m2.id

    @pytest.mark.asyncio
    async def test_list_by_run_empty(self, test_user):
        """Returns empty list when no messages linked to run."""
        from melting.core.dao.agent_runs_dao import agent_runs_dao

        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )
        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="chat",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
            session_id=session.id,
        )

        messages = await chat_messages_dao.list_by_run(run.id)

        assert messages == []
