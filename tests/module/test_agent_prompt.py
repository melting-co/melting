"""Module tests for agent_prompt session management and execution"""
import asyncio
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock, AsyncMock

from melting.agents.agent_prompt import (
    ConversationSessionCache,
    get_session_cache,
    execute_agent_prompt,
    _convert_to_langchain_messages,
)
from melting.agents.conversation_manager import ConversationMessage, MessageRole


# =============================================================================
# ConversationSessionCache tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_or_create_memory_saver_creates_new():
    """Test creating a new MemorySaver for a conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    memory = await cache.get_or_create_memory_saver("test_agent", "conv_123")

    assert memory is not None
    assert await cache.get_session_count() == 1


@pytest.mark.asyncio
async def test_get_or_create_memory_saver_returns_existing():
    """Test returning existing MemorySaver for same conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    memory1 = await cache.get_or_create_memory_saver("test_agent", "conv_123")
    memory2 = await cache.get_or_create_memory_saver("test_agent", "conv_123")

    # Should return the same instance
    assert memory1 is memory2
    assert await cache.get_session_count() == 1


@pytest.mark.asyncio
async def test_get_or_create_memory_saver_different_agents():
    """Test different agents get different MemorySavers for same conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    memory1 = await cache.get_or_create_memory_saver("agent_a", "conv_123")
    memory2 = await cache.get_or_create_memory_saver("agent_b", "conv_123")

    # Different agents should have different MemorySavers
    assert memory1 is not memory2
    assert await cache.get_session_count() == 2


@pytest.mark.asyncio
async def test_cancel_marks_conversation():
    """Test cancelling a conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Create session first
    await cache.get_or_create_memory_saver("test_agent", "conv_123")

    # Cancel it
    await cache.cancel("test_agent", "conv_123")

    # Should be cancelled
    assert await cache.is_cancelled("test_agent", "conv_123") is True


@pytest.mark.asyncio
async def test_cancel_creates_session_if_not_exists():
    """Test cancel creates session entry if it doesn't exist"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Cancel without creating session first
    await cache.cancel("test_agent", "conv_123")

    # Should still be cancelled
    assert await cache.is_cancelled("test_agent", "conv_123") is True


@pytest.mark.asyncio
async def test_is_cancelled_returns_false_for_uncancelled():
    """Test is_cancelled returns False for uncancelled conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    await cache.get_or_create_memory_saver("test_agent", "conv_123")

    assert await cache.is_cancelled("test_agent", "conv_123") is False


@pytest.mark.asyncio
async def test_is_cancelled_returns_false_for_nonexistent():
    """Test is_cancelled returns False for non-existent conversation"""
    cache = ConversationSessionCache(ttl_minutes=30)

    assert await cache.is_cancelled("test_agent", "conv_123") is False


@pytest.mark.asyncio
async def test_clear_removes_cancellation():
    """Test clear removes cancellation state but keeps MemorySaver"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Create and cancel
    memory = await cache.get_or_create_memory_saver("test_agent", "conv_123")
    await cache.cancel("test_agent", "conv_123")
    assert await cache.is_cancelled("test_agent", "conv_123") is True

    # Clear cancellation
    await cache.clear("test_agent", "conv_123")

    # Should no longer be cancelled
    assert await cache.is_cancelled("test_agent", "conv_123") is False

    # But MemorySaver should still be there
    memory2 = await cache.get_or_create_memory_saver("test_agent", "conv_123")
    assert memory is memory2


@pytest.mark.asyncio
async def test_remove_session_deletes_completely():
    """Test remove_session completely removes session"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Create session
    memory1 = await cache.get_or_create_memory_saver("test_agent", "conv_123")
    assert await cache.get_session_count() == 1

    # Remove it
    await cache.remove_session("test_agent", "conv_123")

    # Should be gone
    assert await cache.get_session_count() == 0

    # Getting again should create new instance
    memory2 = await cache.get_or_create_memory_saver("test_agent", "conv_123")
    assert memory1 is not memory2


@pytest.mark.asyncio
async def test_clear_memory_saver_clears_storage():
    """Test clear_memory_saver clears internal storage"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Create session
    memory = await cache.get_or_create_memory_saver("test_agent", "conv_123")

    # Add some data to storage (simulate checkpoint)
    memory.storage["test_key"] = "test_value"

    # Clear storage
    await cache.clear_memory_saver("test_agent", "conv_123")

    # Storage should be empty
    assert len(memory.storage) == 0


@pytest.mark.asyncio
async def test_ttl_cleanup_removes_expired():
    """Test that expired sessions are cleaned up"""
    # Create cache with very short TTL
    cache = ConversationSessionCache(ttl_minutes=0)  # Immediate expiration

    # Manually set created_at to past
    await cache.get_or_create_memory_saver("test_agent", "conv_123")

    # Manually make the session appear expired
    key = cache._make_key("test_agent", "conv_123")
    cache._sessions[key]["created_at"] = datetime.now(timezone.utc) - timedelta(minutes=1)

    # Trigger cleanup by getting a new session
    await cache.get_or_create_memory_saver("test_agent", "conv_456")

    # Old session should be cleaned up
    assert key not in cache._sessions


@pytest.mark.asyncio
async def test_is_cancelled_clears_expired_cancellation():
    """Test that expired cancellation is cleared on check"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Cancel conversation
    await cache.cancel("test_agent", "conv_123")

    # Manually make the cancellation appear expired
    key = cache._make_key("test_agent", "conv_123")
    cache._sessions[key]["cancelled_at"] = datetime.now(timezone.utc) - timedelta(minutes=31)

    # Check cancellation - should return False and clear the expired cancellation
    assert await cache.is_cancelled("test_agent", "conv_123") is False

    # Cancellation should be cleared
    assert cache._sessions[key]["cancelled_at"] is None


@pytest.mark.asyncio
async def test_namespace_isolation():
    """Test that different agent types are properly isolated"""
    cache = ConversationSessionCache(ttl_minutes=30)

    # Create sessions for different agents with same conversation ID
    await cache.get_or_create_memory_saver("agent_a", "conv_123")
    await cache.get_or_create_memory_saver("agent_b", "conv_123")

    # Cancel only agent_a
    await cache.cancel("agent_a", "conv_123")

    # Only agent_a should be cancelled
    assert await cache.is_cancelled("agent_a", "conv_123") is True
    assert await cache.is_cancelled("agent_b", "conv_123") is False


# =============================================================================
# get_session_cache tests
# =============================================================================

def test_get_session_cache_returns_singleton():
    """Test get_session_cache returns the same instance"""
    cache1 = get_session_cache()
    cache2 = get_session_cache()

    assert cache1 is cache2


def test_get_session_cache_returns_conversation_session_cache():
    """Test get_session_cache returns ConversationSessionCache instance"""
    cache = get_session_cache()

    assert isinstance(cache, ConversationSessionCache)


# =============================================================================
# Concurrency tests
# =============================================================================

@pytest.mark.asyncio
async def test_concurrent_access():
    """Test concurrent access to the same session"""
    cache = ConversationSessionCache(ttl_minutes=30)

    async def create_and_check():
        memory = await cache.get_or_create_memory_saver("test_agent", "conv_123")
        return memory

    # Run multiple concurrent requests
    results = await asyncio.gather(*[create_and_check() for _ in range(10)])

    # All should return the same MemorySaver instance
    first = results[0]
    for result in results[1:]:
        assert result is first


@pytest.mark.asyncio
async def test_concurrent_cancel_and_check():
    """Test concurrent cancel and is_cancelled operations"""
    cache = ConversationSessionCache(ttl_minutes=30)

    await cache.get_or_create_memory_saver("test_agent", "conv_123")

    async def cancel_conversation():
        await cache.cancel("test_agent", "conv_123")

    async def check_cancelled():
        return await cache.is_cancelled("test_agent", "conv_123")

    # Run cancel and checks concurrently
    await asyncio.gather(
        cancel_conversation(),
        check_cancelled(),
        check_cancelled(),
        check_cancelled()
    )

    # After all operations, should be cancelled
    assert await cache.is_cancelled("test_agent", "conv_123") is True


# =============================================================================
# _convert_to_langchain_messages tests
# =============================================================================

def test_convert_user_messages():
    """Test converting user messages to LangChain format"""
    from langchain_core.messages import HumanMessage

    messages = [
        ConversationMessage(role=MessageRole.USER, content="Hello"),
        ConversationMessage(role=MessageRole.USER, content="How are you?"),
    ]

    result = _convert_to_langchain_messages(messages)

    assert len(result) == 2
    assert isinstance(result[0], HumanMessage)
    assert result[0].content == "Hello"
    assert isinstance(result[1], HumanMessage)
    assert result[1].content == "How are you?"


def test_convert_assistant_messages():
    """Test converting assistant messages to LangChain format"""
    from langchain_core.messages import AIMessage

    messages = [
        ConversationMessage(role=MessageRole.ASSISTANT, content="I can help you."),
    ]

    result = _convert_to_langchain_messages(messages)

    assert len(result) == 1
    assert isinstance(result[0], AIMessage)
    assert result[0].content == "I can help you."


def test_convert_complete_tool_interaction():
    """Test converting complete tool call + response"""
    from langchain_core.messages import AIMessage, ToolMessage

    messages = [
        ConversationMessage(
            role=MessageRole.ASSISTANT,
            content="Let me search for that.",
            tool_calls=[{"id": "call_123", "name": "search", "args": {"query": "test"}}]
        ),
        ConversationMessage(
            role=MessageRole.TOOL,
            content='{"status": "success", "results": []}',
            tool_call_id="call_123"
        ),
    ]

    result = _convert_to_langchain_messages(messages)

    assert len(result) == 2
    assert isinstance(result[0], AIMessage)
    # LangChain adds type: 'tool_call' - check key fields
    assert result[0].tool_calls[0]["id"] == "call_123"
    assert result[0].tool_calls[0]["name"] == "search"
    assert result[0].tool_calls[0]["args"] == {"query": "test"}
    assert isinstance(result[1], ToolMessage)
    assert result[1].tool_call_id == "call_123"


def test_convert_incomplete_tool_interaction():
    """Test that incomplete tool calls (no response) result in content-only message"""
    from langchain_core.messages import AIMessage

    messages = [
        ConversationMessage(
            role=MessageRole.ASSISTANT,
            content="Let me search.",
            tool_calls=[{"id": "call_123", "name": "search", "args": {}}]
        ),
        # No tool response!
    ]

    result = _convert_to_langchain_messages(messages)

    # Message has content, so it gets included as regular AI message
    # (tool_calls excluded because incomplete)
    assert len(result) == 1
    assert isinstance(result[0], AIMessage)
    assert result[0].content == "Let me search."


def test_convert_mixed_conversation():
    """Test converting a realistic conversation"""
    from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

    messages = [
        ConversationMessage(role=MessageRole.USER, content="Find jobs at Stripe"),
        ConversationMessage(
            role=MessageRole.ASSISTANT,
            content="",
            tool_calls=[{"id": "call_1", "name": "find_jobs", "args": {"company": "Stripe"}}]
        ),
        ConversationMessage(
            role=MessageRole.TOOL,
            content='{"status": "success", "jobs": ["Engineer"]}',
            tool_call_id="call_1"
        ),
        ConversationMessage(role=MessageRole.ASSISTANT, content="I found some jobs at Stripe."),
    ]

    result = _convert_to_langchain_messages(messages)

    assert len(result) == 4
    assert isinstance(result[0], HumanMessage)
    assert isinstance(result[1], AIMessage)
    assert isinstance(result[2], ToolMessage)
    assert isinstance(result[3], AIMessage)


# =============================================================================
# execute_agent_prompt tests (mocked)
# =============================================================================

@pytest.mark.asyncio
async def test_execute_agent_prompt_basic():
    """Test basic execute_agent_prompt flow with mocks"""
    # Create mocks
    mock_manager = MagicMock()
    # load_conversation now returns (messages, trim_info) tuple
    mock_manager.load_conversation = AsyncMock(return_value=([], {"trimmed": False, "cache_hit": False}))
    mock_manager.append_message = AsyncMock(return_value=None)  # None = no trimming

    # Create a mock graph that yields events
    mock_graph = MagicMock()
    mock_compiled = MagicMock()

    # Mock the compile method
    mock_graph.compile.return_value = mock_compiled

    # Create async iterator for events
    async def mock_events(*args, **kwargs):
        yield {
            "event": "on_chat_model_stream",
            "data": {"chunk": MagicMock(content="Hello")}
        }
        yield {
            "event": "on_chat_model_stream",
            "data": {"chunk": MagicMock(content=" world")}
        }

    mock_compiled.astream_events = mock_events
    mock_compiled.aget_state = AsyncMock(return_value=None)

    def create_graph_func(tools):
        return mock_graph

    # Run execute_agent_prompt
    events = []
    async for event in execute_agent_prompt(
        prompt="Test prompt",
        tools=[],
        conversation_manager=mock_manager,
        create_graph_func=create_graph_func,
        agent_type="test",
        conversation_id="conv_123",
        user_id="user_123",
    ):
        events.append(event)

    # Verify events
    token_events = [e for e in events if e["event"] == "token"]
    complete_events = [e for e in events if e["event"] == "complete"]

    assert len(token_events) == 2
    assert token_events[0]["data"]["content"] == "Hello"
    assert token_events[1]["data"]["content"] == " world"
    assert len(complete_events) == 1
    assert complete_events[0]["data"]["conversation_id"] == "conv_123"


@pytest.mark.asyncio
async def test_execute_agent_prompt_error_handling():
    """Test execute_agent_prompt error handling"""
    mock_manager = MagicMock()
    mock_manager.load_conversation = AsyncMock(side_effect=Exception("DB error"))

    def create_graph_func(tools):
        return MagicMock()

    events = []
    async for event in execute_agent_prompt(
        prompt="Test",
        tools=[],
        conversation_manager=mock_manager,
        create_graph_func=create_graph_func,
        agent_type="test",
        conversation_id="conv_123",
        user_id="user_123",
    ):
        events.append(event)

    # Should have error event
    error_events = [e for e in events if e["event"] == "error"]
    assert len(error_events) == 1
    assert "DB error" in error_events[0]["data"]["error"]
