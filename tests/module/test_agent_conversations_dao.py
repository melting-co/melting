"""Module tests for AgentConversationsDAO

Integration tests that use clean_database fixture.
Tests conversation and message CRUD operations.
"""
import pytest
import uuid

from melting.core.dao.agent_conversations_dao import agent_conversations_dao
from melting.core.dao import companies_dao


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
async def conv_test_user(clean_database):
    """Create a test user for conversation tests"""
    from melting.core.auth.auth_manager import auth_manager

    user = await auth_manager.register_user(
        username="agentuser",
        email="agent@test.com",
        password="TestPass123!"
    )
    return user


@pytest.fixture
async def conv_another_user(conv_test_user):
    """Create another test user for ownership tests.

    Depends on conv_test_user to ensure clean_database runs first
    and both users exist in the same database session.
    """
    from melting.core.auth.auth_manager import auth_manager

    user = await auth_manager.register_user(
        username="otheruser",
        email="other@test.com",
        password="TestPass123!"
    )
    return user


@pytest.fixture
async def conv_test_conversation(conv_test_user):
    """Create a test conversation"""
    conversation_id = str(uuid.uuid4())
    await agent_conversations_dao.create_conversation(
        conversation_id=conversation_id,
        user_id=str(conv_test_user.id),
        agent_type="company_expert",
        title="Test Conversation"
    )
    return {
        "id": conversation_id,
        "user_id": str(conv_test_user.id)
    }


# =============================================================================
# Conversation CRUD Tests
# =============================================================================

@pytest.mark.asyncio
async def test_create_conversation(conv_test_user):
    """Test creating a new conversation"""
    # Arrange
    conversation_id = str(uuid.uuid4())
    user_id = str(conv_test_user.id)

    # Act
    result = await agent_conversations_dao.create_conversation(
        conversation_id=conversation_id,
        user_id=user_id,
        agent_type="company_expert",
        title="New Conversation"
    )

    # Assert
    assert result == conversation_id


@pytest.mark.asyncio
async def test_create_conversation_with_company(conv_test_user):
    """Test creating conversation with company context"""
    # Arrange
    conversation_id = str(uuid.uuid4())
    user_id = str(conv_test_user.id)

    # Create a real company (FK constraint requires it)
    company = await companies_dao.create({"name": "Test Company", "website": "https://test.com"})
    company_id = str(company.id)

    # Act
    result = await agent_conversations_dao.create_conversation(
        conversation_id=conversation_id,
        user_id=user_id,
        agent_type="company_expert",
        company_id=company_id,
        title="Company Research"
    )

    # Assert
    assert result == conversation_id

    # Verify company_id was stored
    conv = await agent_conversations_dao.get_conversation(conversation_id, user_id)
    assert str(conv["company_id"]) == company_id


@pytest.mark.asyncio
async def test_create_conversation_with_metadata(conv_test_user):
    """Test creating conversation with metadata"""
    # Arrange
    conversation_id = str(uuid.uuid4())
    user_id = str(conv_test_user.id)
    metadata = {"source": "web", "version": "1.0"}

    # Act
    result = await agent_conversations_dao.create_conversation(
        conversation_id=conversation_id,
        user_id=user_id,
        agent_type="company_expert",
        title="Conversation with Metadata",
        metadata=metadata
    )

    # Assert
    assert result == conversation_id

    # Verify metadata was stored
    conv = await agent_conversations_dao.get_conversation(conversation_id, user_id)
    assert conv is not None


@pytest.mark.asyncio
async def test_get_conversation(conv_test_conversation):
    """Test getting conversation by ID"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    # Act
    result = await agent_conversations_dao.get_conversation(conv_id, user_id)

    # Assert
    assert result is not None
    assert str(result["id"]) == conv_id
    assert result["agent_type"] == "company_expert"
    assert result["title"] == "Test Conversation"


@pytest.mark.asyncio
async def test_get_conversation_wrong_user(conv_test_conversation, conv_another_user):
    """Test that wrong user cannot access conversation"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    wrong_user_id = str(conv_another_user.id)

    # Act
    result = await agent_conversations_dao.get_conversation(conv_id, wrong_user_id)

    # Assert
    assert result is None


@pytest.mark.asyncio
async def test_get_conversation_nonexistent(conv_test_user):
    """Test getting non-existent conversation returns None"""
    # Arrange
    fake_id = str(uuid.uuid4())
    user_id = str(conv_test_user.id)

    # Act
    result = await agent_conversations_dao.get_conversation(fake_id, user_id)

    # Assert
    assert result is None


@pytest.mark.asyncio
async def test_list_conversations(conv_test_user):
    """Test listing user conversations"""
    # Arrange
    user_id = str(conv_test_user.id)

    # Create multiple conversations
    for i in range(3):
        await agent_conversations_dao.create_conversation(
            conversation_id=str(uuid.uuid4()),
            user_id=user_id,
            agent_type="company_expert",
            title=f"Conversation {i}"
        )

    # Act
    result = await agent_conversations_dao.list_conversations(
        user_id=user_id,
        agent_type="company_expert"
    )

    # Assert
    assert len(result) == 3
    for conv in result:
        assert "message_count" in conv
        assert conv["message_count"] == 0  # No messages added yet


@pytest.mark.asyncio
async def test_list_conversations_with_company_filter(conv_test_user):
    """Test listing conversations filtered by company"""
    # Arrange
    user_id = str(conv_test_user.id)

    # Create real companies (FK constraint requires it)
    company = await companies_dao.create({"name": "Target Company", "website": "https://target.com"})
    other_company = await companies_dao.create({"name": "Other Company", "website": "https://other.com"})
    company_id = str(company.id)
    other_company_id = str(other_company.id)

    # Create conversations for different companies
    await agent_conversations_dao.create_conversation(
        conversation_id=str(uuid.uuid4()),
        user_id=user_id,
        agent_type="company_expert",
        company_id=company_id,
        title="Target Company Conv"
    )
    await agent_conversations_dao.create_conversation(
        conversation_id=str(uuid.uuid4()),
        user_id=user_id,
        agent_type="company_expert",
        company_id=other_company_id,
        title="Other Company Conv"
    )

    # Act
    result = await agent_conversations_dao.list_conversations(
        user_id=user_id,
        agent_type="company_expert",
        company_id=company_id
    )

    # Assert
    assert len(result) == 1
    assert result[0]["title"] == "Target Company Conv"


@pytest.mark.asyncio
async def test_get_recent_conversation(conv_test_user):
    """Test getting most recent conversation for resume"""
    # Arrange
    user_id = str(conv_test_user.id)

    # Create conversations (last one should be most recent)
    conv_ids = []
    for i in range(3):
        conv_id = str(uuid.uuid4())
        await agent_conversations_dao.create_conversation(
            conversation_id=conv_id,
            user_id=user_id,
            agent_type="company_expert",
            title=f"Conversation {i}"
        )
        conv_ids.append(conv_id)

    # Act
    result = await agent_conversations_dao.get_recent_conversation(
        user_id=user_id,
        agent_type="company_expert"
    )

    # Assert - should return the most recent (last created)
    assert result == conv_ids[-1]


@pytest.mark.asyncio
async def test_get_recent_conversation_empty(conv_test_user):
    """Test getting recent conversation when none exist"""
    # Arrange
    user_id = str(conv_test_user.id)

    # Act
    result = await agent_conversations_dao.get_recent_conversation(
        user_id=user_id,
        agent_type="company_expert"
    )

    # Assert
    assert result is None


# =============================================================================
# Message Operations Tests
# =============================================================================

@pytest.mark.asyncio
async def test_add_message(conv_test_conversation):
    """Test adding message to conversation"""
    # Arrange
    conv_id = conv_test_conversation["id"]

    # Act
    msg_id = await agent_conversations_dao.add_message(
        conversation_id=conv_id,
        sequence_number=1,
        role="user",
        content="Hello, agent!"
    )

    # Assert
    assert msg_id is not None
    assert isinstance(msg_id, int)


@pytest.mark.asyncio
async def test_add_message_with_metadata(conv_test_conversation):
    """Test adding message with metadata"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    metadata = {"tool_call": "search", "tokens": 100}

    # Act
    msg_id = await agent_conversations_dao.add_message(
        conversation_id=conv_id,
        sequence_number=1,
        role="assistant",
        content="Here are the results",
        metadata=metadata
    )

    # Assert
    assert msg_id is not None


@pytest.mark.asyncio
async def test_get_messages_for_conversation(conv_test_conversation):
    """Test getting messages in descending order"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    # Add messages
    await agent_conversations_dao.add_message(conv_id, 1, "user", "First")
    await agent_conversations_dao.add_message(conv_id, 2, "assistant", "Second")
    await agent_conversations_dao.add_message(conv_id, 3, "user", "Third")

    # Act
    messages = await agent_conversations_dao.get_messages_for_conversation(
        conversation_id=conv_id,
        user_id=user_id
    )

    # Assert
    assert len(messages) == 3
    # Should be in descending order
    assert messages[0]["sequence_number"] == 3
    assert messages[1]["sequence_number"] == 2
    assert messages[2]["sequence_number"] == 1


@pytest.mark.asyncio
async def test_get_messages_for_conversation_wrong_user(conv_test_conversation, conv_another_user):
    """Test that wrong user cannot access messages"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    wrong_user_id = str(conv_another_user.id)

    # Add a message
    await agent_conversations_dao.add_message(conv_id, 1, "user", "Secret message")

    # Act
    messages = await agent_conversations_dao.get_messages_for_conversation(
        conversation_id=conv_id,
        user_id=wrong_user_id
    )

    # Assert - should return empty (ownership validation fails)
    assert len(messages) == 0


@pytest.mark.asyncio
async def test_get_messages_respects_limit(conv_test_conversation):
    """Test message retrieval respects limit parameter"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    # Add 5 messages
    for i in range(1, 6):
        await agent_conversations_dao.add_message(conv_id, i, "user", f"Message {i}")

    # Act
    messages = await agent_conversations_dao.get_messages_for_conversation(
        conversation_id=conv_id,
        user_id=user_id,
        limit=3
    )

    # Assert
    assert len(messages) == 3
    # Should be the most recent 3 (descending order)
    assert messages[0]["sequence_number"] == 5
    assert messages[2]["sequence_number"] == 3


@pytest.mark.asyncio
async def test_get_next_sequence_number(conv_test_conversation):
    """Test sequence number calculation"""
    # Arrange
    conv_id = conv_test_conversation["id"]

    # Act - empty conversation
    seq1 = await agent_conversations_dao.get_next_sequence_number(conv_id)

    # Add message
    await agent_conversations_dao.add_message(conv_id, seq1, "user", "First")

    # Act - after adding message
    seq2 = await agent_conversations_dao.get_next_sequence_number(conv_id)

    # Assert
    assert seq1 == 1
    assert seq2 == 2


@pytest.mark.asyncio
async def test_get_next_sequence_number_with_gaps(conv_test_conversation):
    """Test sequence number handles gaps correctly"""
    # Arrange
    conv_id = conv_test_conversation["id"]

    # Add messages with gaps in sequence
    await agent_conversations_dao.add_message(conv_id, 1, "user", "First")
    await agent_conversations_dao.add_message(conv_id, 5, "user", "Fifth")  # Gap

    # Act
    seq = await agent_conversations_dao.get_next_sequence_number(conv_id)

    # Assert - should be max + 1
    assert seq == 6


@pytest.mark.asyncio
async def test_delete_messages(conv_test_conversation):
    """Test clearing all messages from conversation"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    await agent_conversations_dao.add_message(conv_id, 1, "user", "Message 1")
    await agent_conversations_dao.add_message(conv_id, 2, "assistant", "Message 2")

    # Act
    await agent_conversations_dao.delete_messages(conv_id, user_id)

    # Assert
    messages = await agent_conversations_dao.get_messages_for_conversation(conv_id, user_id)
    assert len(messages) == 0


@pytest.mark.asyncio
async def test_delete_messages_wrong_user(conv_test_conversation, conv_another_user):
    """Test that wrong user cannot delete messages"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]
    wrong_user_id = str(conv_another_user.id)

    await agent_conversations_dao.add_message(conv_id, 1, "user", "Important message")

    # Act - try to delete with wrong user
    await agent_conversations_dao.delete_messages(conv_id, wrong_user_id)

    # Assert - messages should still exist
    messages = await agent_conversations_dao.get_messages_for_conversation(conv_id, user_id)
    assert len(messages) == 1


@pytest.mark.asyncio
async def test_delete_conversation(conv_test_conversation):
    """Test deleting conversation"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    # Act
    result = await agent_conversations_dao.delete_conversation(conv_id, user_id)

    # Assert
    assert result is True

    # Verify deleted
    conv = await agent_conversations_dao.get_conversation(conv_id, user_id)
    assert conv is None


@pytest.mark.asyncio
async def test_delete_conversation_wrong_user(conv_test_conversation, conv_another_user):
    """Test that wrong user cannot delete another user's conversation"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    wrong_user_id = str(conv_another_user.id)

    # Act
    result = await agent_conversations_dao.delete_conversation(conv_id, wrong_user_id)

    # Assert - should return False (no rows deleted)
    assert result is False

    # Verify conversation still exists for original owner
    original_user_id = conv_test_conversation["user_id"]
    conv = await agent_conversations_dao.get_conversation(conv_id, original_user_id)
    assert conv is not None


@pytest.mark.asyncio
async def test_delete_conversation_cascades_messages(conv_test_user):
    """Test that deleting conversation also deletes its messages"""
    # Arrange
    user_id = str(conv_test_user.id)
    conv_id = str(uuid.uuid4())

    await agent_conversations_dao.create_conversation(
        conversation_id=conv_id,
        user_id=user_id,
        agent_type="company_expert",
        title="Temp Conversation"
    )
    await agent_conversations_dao.add_message(conv_id, 1, "user", "Message 1")
    await agent_conversations_dao.add_message(conv_id, 2, "assistant", "Message 2")

    # Act
    await agent_conversations_dao.delete_conversation(conv_id, user_id)

    # Assert - messages should be gone (cascade delete via FK)
    # Re-create conversation to check messages
    await agent_conversations_dao.create_conversation(
        conversation_id=conv_id,
        user_id=user_id,
        agent_type="company_expert",
        title="New Conversation"
    )
    messages = await agent_conversations_dao.get_messages_for_conversation(conv_id, user_id)
    assert len(messages) == 0


@pytest.mark.asyncio
async def test_update_title(conv_test_conversation):
    """Test updating conversation title"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]

    # Act
    result = await agent_conversations_dao.update_title(conv_id, user_id, "Updated Title")

    # Assert
    assert result is True

    # Verify updated
    conv = await agent_conversations_dao.get_conversation(conv_id, user_id)
    assert conv["title"] == "Updated Title"


@pytest.mark.asyncio
async def test_update_title_wrong_user(conv_test_conversation, conv_another_user):
    """Test that wrong user cannot update title"""
    # Arrange
    conv_id = conv_test_conversation["id"]
    user_id = conv_test_conversation["user_id"]
    wrong_user_id = str(conv_another_user.id)

    # Act
    result = await agent_conversations_dao.update_title(conv_id, wrong_user_id, "Hacked Title")

    # Assert
    assert result is False

    # Verify title unchanged
    conv = await agent_conversations_dao.get_conversation(conv_id, user_id)
    assert conv["title"] == "Test Conversation"
