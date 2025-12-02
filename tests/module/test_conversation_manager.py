"""Module tests for conversation_manager trimming and message handling"""
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from melting.agents.conversation_manager import (
    ConversationManager,
    ConversationMessage,
    ConversationCache,
    MessageRole,
)


# =============================================================================
# ConversationMessage tests
# =============================================================================

def test_conversation_message_sequence_number():
    """Test sequence_number is stored and retrieved"""
    msg = ConversationMessage(
        role=MessageRole.USER,
        content="Hello",
        sequence_number=42
    )

    assert msg.sequence_number == 42


def test_conversation_message_from_db_format_includes_sequence():
    """Test from_db_format includes sequence_number"""
    row = {
        "role": "user",
        "content": "Hello",
        "sequence_number": 10,
        "created_at": datetime.now(timezone.utc),
        "metadata": None
    }

    msg = ConversationMessage.from_db_format(row)

    assert msg.sequence_number == 10


def test_conversation_message_to_langchain_includes_metadata():
    """Test to_langchain_message includes sequence in metadata"""
    msg = ConversationMessage(
        role=MessageRole.USER,
        content="Hello",
        sequence_number=5
    )

    lc_msg = msg.to_langchain_message()

    assert lc_msg.metadata == {"seq": 5}


def test_conversation_message_to_langchain_no_sequence():
    """Test to_langchain_message with no sequence_number"""
    msg = ConversationMessage(
        role=MessageRole.USER,
        content="Hello"
    )

    lc_msg = msg.to_langchain_message()

    assert lc_msg.metadata == {}


# =============================================================================
# ConversationCache tests
# =============================================================================

def test_cache_set_and_get():
    """Test basic cache set and get"""
    cache = ConversationCache(ttl_seconds=300)

    messages = [
        ConversationMessage(role=MessageRole.USER, content="Hello")
    ]

    cache.set("conv_123", messages, tokens=100)
    cached = cache.get("conv_123")

    assert cached is not None
    assert len(cached.messages) == 1
    assert cached.total_tokens_estimate == 100


def test_cache_invalidate():
    """Test cache invalidation"""
    cache = ConversationCache(ttl_seconds=300)

    messages = [ConversationMessage(role=MessageRole.USER, content="Hello")]
    cache.set("conv_123", messages, tokens=100)

    cache.invalidate("conv_123")

    assert cache.get("conv_123") is None


# =============================================================================
# ConversationManager.load_conversation tests
# =============================================================================

@pytest.mark.asyncio
async def test_load_conversation_returns_trim_info():
    """Test load_conversation returns trim_info when requested"""
    manager = ConversationManager(agent_type="test", max_tokens=8000)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        mock_dao.get_messages_for_conversation = AsyncMock(return_value=[
            {"role": "user", "content": "Hello", "sequence_number": 1, "metadata": None, "created_at": datetime.now(timezone.utc)}
        ])

        messages, trim_info = await manager.load_conversation(
            "conv_123", "user_123", return_trim_info=True
        )

        assert isinstance(messages, list)
        assert isinstance(trim_info, dict)
        assert "trimmed" in trim_info
        assert "cache_hit" in trim_info


@pytest.mark.asyncio
async def test_load_conversation_cache_hit():
    """Test load_conversation returns cache_hit=True from cache"""
    manager = ConversationManager(agent_type="test", max_tokens=8000)

    # Pre-populate cache
    messages = [ConversationMessage(role=MessageRole.USER, content="Hello", sequence_number=1)]
    manager._cache.set("conv_123", messages, tokens=100)

    result, trim_info = await manager.load_conversation(
        "conv_123", "user_123", return_trim_info=True
    )

    assert trim_info["cache_hit"] is True


@pytest.mark.asyncio
async def test_load_conversation_trims_by_tokens():
    """Test load_conversation trims messages when over token limit"""
    # Use very small max_tokens to force trimming
    manager = ConversationManager(agent_type="test", max_tokens=50)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        # Create messages that exceed token limit
        # 50 tokens = 200 chars (4 chars per token)
        now = datetime.now(timezone.utc)
        mock_dao.get_messages_for_conversation = AsyncMock(return_value=[
            {"role": "user", "content": "A" * 100, "sequence_number": 1, "metadata": None, "created_at": now},  # 25 tokens - newest
            {"role": "assistant", "content": "B" * 100, "sequence_number": 2, "metadata": None, "created_at": now},  # 25 tokens
            {"role": "user", "content": "C" * 100, "sequence_number": 3, "metadata": None, "created_at": now},  # 25 tokens - oldest
        ])

        messages, trim_info = await manager.load_conversation(
            "conv_123", "user_123", return_trim_info=True
        )

        # Should trim oldest messages
        assert trim_info["trimmed"] is True
        assert len(messages) < 3


@pytest.mark.asyncio
async def test_load_conversation_empty():
    """Test load_conversation with no messages"""
    manager = ConversationManager(agent_type="test", max_tokens=8000)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        mock_dao.get_messages_for_conversation = AsyncMock(return_value=[])

        messages, trim_info = await manager.load_conversation(
            "conv_123", "user_123", return_trim_info=True
        )

        assert messages == []
        assert trim_info["trimmed"] is False


# =============================================================================
# ConversationManager.append_message tests
# =============================================================================

@pytest.mark.asyncio
async def test_append_message_returns_none_when_no_trimming():
    """Test append_message returns None when no trimming needed"""
    manager = ConversationManager(agent_type="test", max_tokens=8000)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        mock_dao.get_next_sequence_number = AsyncMock(return_value=1)
        mock_dao.add_message = AsyncMock(return_value=1)

        message = ConversationMessage(role=MessageRole.USER, content="Hello")
        result = await manager.append_message("conv_123", message)

        # No cache = no trimming info
        assert result is None


@pytest.mark.asyncio
async def test_append_message_assigns_sequence_number():
    """Test append_message assigns sequence_number to message"""
    manager = ConversationManager(agent_type="test", max_tokens=8000)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        mock_dao.get_next_sequence_number = AsyncMock(return_value=42)
        mock_dao.add_message = AsyncMock(return_value=1)

        message = ConversationMessage(role=MessageRole.USER, content="Hello")
        await manager.append_message("conv_123", message)

        assert message.sequence_number == 42


@pytest.mark.asyncio
async def test_append_message_returns_trimmed_when_over_limit():
    """Test append_message returns trimmed messages when cache exceeds limit"""
    # Very small limit to force trimming (20 tokens = 80 chars)
    manager = ConversationManager(agent_type="test", max_tokens=20)

    # Pre-populate cache with messages that together with new message exceed limit
    # Old message: "A" * 100 = 25 tokens
    old_msg = ConversationMessage(role=MessageRole.USER, content="A" * 100, sequence_number=1)
    manager._cache.set("conv_123", [old_msg], tokens=25)

    with patch('melting.agents.conversation_manager.agent_conversations_dao') as mock_dao:
        mock_dao.get_next_sequence_number = AsyncMock(return_value=2)
        mock_dao.add_message = AsyncMock(return_value=2)

        # Add message that together with old exceeds limit
        # New message: "B" * 100 = 25 tokens
        # Total: 50 tokens > 20 max_tokens
        new_msg = ConversationMessage(role=MessageRole.USER, content="B" * 100)
        result = await manager.append_message("conv_123", new_msg)

        # Should return the trimmed old message since total exceeds limit
        assert result is not None
        assert len(result) >= 1
        assert result[0].sequence_number == 1


# =============================================================================
# ConversationManager.convert_to_remove_messages tests
# =============================================================================

def test_convert_to_remove_messages_basic():
    """Test basic conversion of trimmed messages to RemoveMessage"""
    from langchain_core.messages import HumanMessage, RemoveMessage

    manager = ConversationManager(agent_type="test")

    # Create trimmed messages
    trimmed = [
        ConversationMessage(role=MessageRole.USER, content="Old", sequence_number=1),
        ConversationMessage(role=MessageRole.USER, content="Also old", sequence_number=2),
    ]

    # Create checkpoint messages with matching seq in metadata
    checkpoint = [
        HumanMessage(content="Old", id="msg-1", metadata={"seq": 1}),
        HumanMessage(content="Also old", id="msg-2", metadata={"seq": 2}),
        HumanMessage(content="New", id="msg-3", metadata={"seq": 3}),
    ]

    remove = manager.convert_to_remove_messages(trimmed, checkpoint)

    assert len(remove) == 2
    assert all(isinstance(r, RemoveMessage) for r in remove)


def test_convert_to_remove_messages_no_match():
    """Test convert_to_remove_messages when no matching messages in checkpoint"""
    from langchain_core.messages import HumanMessage

    manager = ConversationManager(agent_type="test")

    trimmed = [
        ConversationMessage(role=MessageRole.USER, content="Old", sequence_number=1),
    ]

    # Checkpoint has different seq numbers
    checkpoint = [
        HumanMessage(content="Other", id="msg-5", metadata={"seq": 5}),
    ]

    remove = manager.convert_to_remove_messages(trimmed, checkpoint)

    assert len(remove) == 0


def test_convert_to_remove_messages_empty_trimmed():
    """Test convert_to_remove_messages with empty trimmed list"""
    from langchain_core.messages import HumanMessage

    manager = ConversationManager(agent_type="test")

    checkpoint = [
        HumanMessage(content="Message", id="msg-1", metadata={"seq": 1}),
    ]

    remove = manager.convert_to_remove_messages([], checkpoint)

    assert remove == []


def test_convert_to_remove_messages_no_sequence_number():
    """Test convert_to_remove_messages with missing sequence_number"""
    from langchain_core.messages import HumanMessage

    manager = ConversationManager(agent_type="test")

    # Trimmed message without sequence_number
    trimmed = [
        ConversationMessage(role=MessageRole.USER, content="Old"),
    ]

    checkpoint = [
        HumanMessage(content="Old", id="msg-1", metadata={"seq": 1}),
    ]

    remove = manager.convert_to_remove_messages(trimmed, checkpoint)

    # Should return empty since no sequence to match
    assert remove == []
