"""Module tests for MessagesDAO"""

import pytest
from uuid import uuid4
from datetime import datetime

from melting.core.dao.messages_dao import messages_dao
from melting.core.dao import users_dao, contacts_dao, companies_dao


@pytest.fixture
async def test_user_for_messages(clean_database):
    """Create a test user for message tests"""
    from melting.core.auth.auth_manager import auth_manager

    user = await auth_manager.register_user(
        username="msguser",
        email="msguser@test.com",
        password="TestPass123!"
    )
    return user


@pytest.fixture
async def test_company_for_messages(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://testco.com"
    })
    return company


@pytest.fixture
async def test_contact_for_messages(test_company_for_messages):
    """Create a test contact"""
    contact = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Doe",
        "email": "jane@testco.com",
        "company_id": test_company_for_messages.id
    })
    return contact


@pytest.mark.asyncio
async def test_create_message(test_user_for_messages, test_contact_for_messages, test_company_for_messages):
    """Test creating a message with all fields"""
    now = datetime.now()

    message_data = {
        "user_id": test_user_for_messages.id,
        "contact_id": test_contact_for_messages["id"],
        "company_id": test_company_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "jane@testco.com",
        "subject": "Test Subject",
        "body_text": "Hello, this is a test email.",
        "gmail_message_id": "msg_12345",
        "gmail_thread_id": "thread_12345",
        "direction": "sent",
        "status": "sent",
        "template_id": "cold_outreach",
        "sent_at": now
    }

    message = await messages_dao.create_message(message_data)

    assert message["id"] is not None
    assert message["user_id"] == test_user_for_messages.id
    assert message["contact_id"] == test_contact_for_messages["id"]
    assert message["company_id"] == test_company_for_messages.id
    assert message["from_email"] == "user@gmail.com"
    assert message["to_email"] == "jane@testco.com"
    assert message["subject"] == "Test Subject"
    assert message["body_text"] == "Hello, this is a test email."
    assert message["gmail_message_id"] == "msg_12345"
    assert message["gmail_thread_id"] == "thread_12345"
    assert message["direction"] == "sent"
    assert message["status"] == "sent"
    assert message["template_id"] == "cold_outreach"
    assert message["created_at"] is not None


@pytest.mark.asyncio
async def test_create_message_minimal(test_user_for_messages):
    """Test creating a message with only required fields"""
    message_data = {
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Minimal Test",
        "body_text": "Minimal body",
        "direction": "sent"
    }

    message = await messages_dao.create_message(message_data)

    assert message["id"] is not None
    assert message["contact_id"] is None
    assert message["company_id"] is None
    assert message["gmail_message_id"] is None
    assert message["template_id"] is None


@pytest.mark.asyncio
async def test_get_message_by_id(test_user_for_messages):
    """Test getting message by ID"""
    created = await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent"
    })

    message = await messages_dao.get_by_id(created["id"])

    assert message is not None
    assert message["id"] == created["id"]
    assert message["subject"] == "Test"


@pytest.mark.asyncio
async def test_get_message_by_id_not_found(clean_database):
    """Test getting non-existent message returns None"""
    message = await messages_dao.get_by_id(str(uuid4()))
    assert message is None


@pytest.mark.asyncio
async def test_get_message_by_gmail_message_id(test_user_for_messages):
    """Test getting message by Gmail message ID"""
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent",
        "gmail_message_id": "unique_gmail_id_123"
    })

    message = await messages_dao.get_by_gmail_message_id("unique_gmail_id_123")

    assert message is not None
    assert message["gmail_message_id"] == "unique_gmail_id_123"


@pytest.mark.asyncio
async def test_get_message_by_gmail_message_id_not_found(clean_database):
    """Test getting message by non-existent Gmail ID returns None"""
    message = await messages_dao.get_by_gmail_message_id("nonexistent_id")
    assert message is None


@pytest.mark.asyncio
async def test_get_user_messages(test_user_for_messages):
    """Test getting all messages for a user"""
    # Create multiple messages
    for i in range(3):
        await messages_dao.create_message({
            "user_id": test_user_for_messages.id,
            "from_email": "user@gmail.com",
            "to_email": f"recipient{i}@example.com",
            "subject": f"Test {i}",
            "body_text": f"Body {i}",
            "direction": "sent"
        })

    messages = await messages_dao.get_user_messages(test_user_for_messages.id)

    assert len(messages) == 3


@pytest.mark.asyncio
async def test_get_user_messages_filter_by_direction(test_user_for_messages):
    """Test filtering messages by direction"""
    # Create sent messages
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Sent 1",
        "body_text": "Body",
        "direction": "sent"
    })
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Sent 2",
        "body_text": "Body",
        "direction": "sent"
    })

    # Create received message
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "sender@example.com",
        "to_email": "user@gmail.com",
        "subject": "Received 1",
        "body_text": "Body",
        "direction": "received"
    })

    sent_messages = await messages_dao.get_user_messages(
        test_user_for_messages.id,
        direction="sent"
    )

    assert len(sent_messages) == 2
    for msg in sent_messages:
        assert msg["direction"] == "sent"


@pytest.mark.asyncio
async def test_get_user_messages_filter_by_contact(test_user_for_messages, test_contact_for_messages):
    """Test filtering messages by contact"""
    # Create message with contact
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "contact_id": test_contact_for_messages["id"],
        "from_email": "user@gmail.com",
        "to_email": "jane@testco.com",
        "subject": "To Contact",
        "body_text": "Body",
        "direction": "sent"
    })

    # Create message without contact
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "other@example.com",
        "subject": "To Other",
        "body_text": "Body",
        "direction": "sent"
    })

    contact_messages = await messages_dao.get_user_messages(
        test_user_for_messages.id,
        contact_id=test_contact_for_messages["id"]
    )

    assert len(contact_messages) == 1
    assert contact_messages[0]["contact_id"] == test_contact_for_messages["id"]


@pytest.mark.asyncio
async def test_get_user_messages_pagination(test_user_for_messages):
    """Test pagination in message retrieval"""
    # Create 5 messages
    for i in range(5):
        await messages_dao.create_message({
            "user_id": test_user_for_messages.id,
            "from_email": "user@gmail.com",
            "to_email": f"recipient{i}@example.com",
            "subject": f"Test {i}",
            "body_text": f"Body {i}",
            "direction": "sent"
        })

    # Get first 2
    page1 = await messages_dao.get_user_messages(
        test_user_for_messages.id,
        limit=2,
        offset=0
    )
    assert len(page1) == 2

    # Get next 2
    page2 = await messages_dao.get_user_messages(
        test_user_for_messages.id,
        limit=2,
        offset=2
    )
    assert len(page2) == 2

    # Verify no overlap
    page1_ids = {m["id"] for m in page1}
    page2_ids = {m["id"] for m in page2}
    assert len(page1_ids & page2_ids) == 0


@pytest.mark.asyncio
async def test_get_thread_messages(test_user_for_messages):
    """Test getting all messages in a Gmail thread"""
    thread_id = "test_thread_123"

    # Create messages in same thread
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Thread Message 1",
        "body_text": "First message",
        "direction": "sent",
        "gmail_thread_id": thread_id,
        "sent_at": datetime(2024, 1, 1, 10, 0)
    })
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "recipient@example.com",
        "to_email": "user@gmail.com",
        "subject": "Re: Thread Message 1",
        "body_text": "Reply",
        "direction": "received",
        "gmail_thread_id": thread_id,
        "received_at": datetime(2024, 1, 1, 11, 0)
    })

    # Create message in different thread
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "other@example.com",
        "subject": "Different Thread",
        "body_text": "Other message",
        "direction": "sent",
        "gmail_thread_id": "other_thread"
    })

    thread_messages = await messages_dao.get_thread_messages(
        test_user_for_messages.id,
        thread_id
    )

    assert len(thread_messages) == 2
    for msg in thread_messages:
        assert msg["gmail_thread_id"] == thread_id


@pytest.mark.asyncio
async def test_get_conversation_with_contact(test_user_for_messages, test_contact_for_messages):
    """Test getting conversation with a contact"""
    # Create messages with contact
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "contact_id": test_contact_for_messages["id"],
        "from_email": "user@gmail.com",
        "to_email": "jane@testco.com",
        "subject": "Hello",
        "body_text": "First message",
        "direction": "sent",
        "sent_at": datetime(2024, 1, 1, 10, 0)
    })
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "contact_id": test_contact_for_messages["id"],
        "from_email": "jane@testco.com",
        "to_email": "user@gmail.com",
        "subject": "Re: Hello",
        "body_text": "Reply",
        "direction": "received",
        "received_at": datetime(2024, 1, 1, 11, 0)
    })

    conversation = await messages_dao.get_conversation_with_contact(
        test_user_for_messages.id,
        test_contact_for_messages["id"]
    )

    assert len(conversation) == 2
    # Should be ordered by time
    assert conversation[0]["direction"] == "sent"
    assert conversation[1]["direction"] == "received"


@pytest.mark.asyncio
async def test_update_message(test_user_for_messages):
    """Test updating a message"""
    message = await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "recipient@example.com",
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent"
    })

    updated = await messages_dao.update_message(message["id"], {
        "gmail_message_id": "new_gmail_id",
        "gmail_thread_id": "new_thread_id",
        "status": "delivered"
    })

    assert updated["gmail_message_id"] == "new_gmail_id"
    assert updated["gmail_thread_id"] == "new_thread_id"
    assert updated["status"] == "delivered"
    # Original fields unchanged
    assert updated["subject"] == "Test"


@pytest.mark.asyncio
async def test_update_message_not_found(clean_database):
    """Test updating non-existent message returns None"""
    updated = await messages_dao.update_message(str(uuid4()), {
        "status": "delivered"
    })
    assert updated is None


@pytest.mark.asyncio
async def test_count_messages_by_company(test_user_for_messages, test_company_for_messages):
    """Test count_messages_by_company returns correct count"""
    # Create test messages for the company
    for i in range(3):
        await messages_dao.create_message({
            "user_id": test_user_for_messages.id,
            "company_id": test_company_for_messages.id,
            "from_email": "user@gmail.com",
            "to_email": f"contact{i}@testco.com",
            "subject": f"Test {i}",
            "body_text": f"Body {i}",
            "direction": "sent",
            "status": "sent"
        })

    # Count messages
    count = await messages_dao.count_messages_by_company(
        user_id=test_user_for_messages.id,
        company_id=test_company_for_messages.id
    )

    assert count == 3


@pytest.mark.asyncio
async def test_count_messages_by_company_empty(test_user_for_messages, test_company_for_messages):
    """Test count_messages_by_company returns 0 when no messages exist"""
    count = await messages_dao.count_messages_by_company(
        user_id=test_user_for_messages.id,
        company_id=test_company_for_messages.id
    )

    assert count == 0


@pytest.mark.asyncio
async def test_count_messages_by_company_filters_by_user(test_user_for_messages, test_company_for_messages):
    """Test count_messages_by_company only counts messages for the specific user"""
    from melting.core.auth.auth_manager import auth_manager

    # Create another user
    other_user = await auth_manager.register_user(
        username="otheruser",
        email="other@test.com",
        password="TestPass123!"
    )

    # Create message for test_user
    await messages_dao.create_message({
        "user_id": test_user_for_messages.id,
        "company_id": test_company_for_messages.id,
        "from_email": "user@gmail.com",
        "to_email": "contact@testco.com",
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent"
    })

    # Create message for other_user (same company)
    await messages_dao.create_message({
        "user_id": other_user.id,
        "company_id": test_company_for_messages.id,
        "from_email": "other@gmail.com",
        "to_email": "contact@testco.com",
        "subject": "Other Test",
        "body_text": "Other Body",
        "direction": "sent"
    })

    # Count should only include test_user's messages
    count = await messages_dao.count_messages_by_company(
        user_id=test_user_for_messages.id,
        company_id=test_company_for_messages.id
    )

    assert count == 1
