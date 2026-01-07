"""Module tests for MessageManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.outreach.message_manager import MessageManager
from melting.core.dao.models import Message, Template
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


def create_mock_user(user_id: str = "user-123") -> MagicMock:
    """Create a mock User object for testing"""
    user = MagicMock()
    user.id = user_id
    user.model_dump = MagicMock(return_value={"id": user_id, "name": "Test User"})
    return user


def create_mock_contact(
    contact_id: str = "contact-123",
    email: str = "contact@company.com",
    first_name: str = "John",
    last_name: str = "Doe",
    title: str = "Recruiter",
    company_id: str = "company-123",
) -> dict:
    """Create a mock contact dict for testing"""
    return {
        "id": contact_id,
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "title": title,
        "company_id": company_id,
    }


def create_mock_message(
    message_id: str = "message-123",
    user_id: str = "user-123",
    status: str = "draft",
    direction: str = "sent",
) -> Message:
    """Create a mock Message model object for testing"""
    now = datetime.now()
    return Message(
        id=message_id,
        user_id=user_id,
        status=status,
        direction=direction,
        subject="Test Subject",
        body_text="Test body",
        from_email="user@test.com",
        to_email="contact@company.com",
        contact_id="contact-123",
        company_id="company-123",
        created_at=now,
        updated_at=now,
    )


def create_mock_template(
    template_id: str = "template-123",
    name: str = "Test Template",
    category: str = "outreach",
) -> Template:
    """Create a mock Template model object for testing"""
    now = datetime.now()
    return Template(
        id=template_id,
        name=name,
        subject_template="Hello {{contact.first_name}}",
        body_template="Hi there",
        category=category,
        is_system=True,
        is_favorite=False,
        user_id=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


class TestMessageManagerGetMessage:
    """Test get_message functionality"""

    @pytest.mark.asyncio
    async def test_get_message_success(self):
        """Test getting a specific message"""
        manager = MessageManager()
        mock_message = create_mock_message()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            result = await manager.get_message("user-123", "message-123")

            assert result.id == "message-123"

    @pytest.mark.asyncio
    async def test_get_message_not_found(self):
        """Test getting non-existent message raises ResourceNotFoundException"""
        manager = MessageManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Message not found"):
                await manager.get_message("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_get_message_wrong_user(self):
        """Test getting message belonging to different user"""
        manager = MessageManager()
        mock_message = create_mock_message(user_id="other-user")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ResourceNotFoundException, match="Message not found"):
                await manager.get_message("user-123", "message-123")

    @pytest.mark.asyncio
    async def test_get_message_empty_id(self):
        """Test getting with empty message ID raises ValidationException"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Message ID is required"):
            await manager.get_message("user-123", "")


class TestMessageManagerSendMessage:
    """Test send_message functionality"""

    @pytest.mark.asyncio
    async def test_send_message_success(self):
        """Test sending a message"""
        manager = MessageManager()
        mock_contact = create_mock_contact()
        mock_gmail_result = {
            "gmail_message_id": "gmail-123",
            "gmail_thread_id": "thread-123"
        }
        mock_message = {"id": "message-123", "status": "sent"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.outreach.message_manager.user_manager") as mock_user_manager, \
             patch("melting.core.outreach.message_manager.gmail_client") as mock_gmail, \
             patch("melting.core.outreach.message_manager.gmail_usage_tracker") as mock_tracker, \
             patch("melting.core.outreach.contact_lifecycle_manager.contact_lifecycle_manager") as mock_lifecycle:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_user_manager.get_valid_gmail_credentials = AsyncMock(
                return_value=("access_token", "user@gmail.com")
            )
            mock_gmail.send_email = AsyncMock(return_value=mock_gmail_result)
            mock_messages_dao.create_message = AsyncMock(return_value=mock_message)
            mock_tracker.track_usage = AsyncMock()
            mock_lifecycle.record_outreach = AsyncMock()

            result = await manager.send_message(
                user_id="user-123",
                contact_id="contact-123",
                subject="Hello",
                body="Test message",
            )

            assert result["status"] == "sent"
            mock_gmail.send_email.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_message_contact_not_found(self):
        """Test sending to non-existent contact raises ResourceNotFoundException"""
        manager = MessageManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact not found"):
                await manager.send_message(
                    user_id="user-123",
                    contact_id="nonexistent",
                    subject="Hello",
                    body="Test",
                )

    @pytest.mark.asyncio
    async def test_send_message_no_email(self):
        """Test sending to contact without email raises ValidationException"""
        manager = MessageManager()
        mock_contact = create_mock_contact(email=None)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="does not have an email"):
                await manager.send_message(
                    user_id="user-123",
                    contact_id="contact-123",
                    subject="Hello",
                    body="Test",
                )


class TestMessageManagerSendDraft:
    """Test send_draft functionality"""

    @pytest.mark.asyncio
    async def test_send_draft_success(self):
        """Test sending a draft message"""
        manager = MessageManager()
        mock_draft = create_mock_message(status="draft")
        mock_draft.contact_id = "contact-123"
        mock_contact = create_mock_contact()
        mock_gmail_result = {
            "gmail_message_id": "gmail-123",
            "gmail_thread_id": "thread-123"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.outreach.message_manager.user_manager") as mock_user_manager, \
             patch("melting.core.outreach.message_manager.gmail_client") as mock_gmail, \
             patch("melting.core.outreach.message_manager.gmail_usage_tracker") as mock_tracker, \
             patch("melting.core.outreach.contact_lifecycle_manager.contact_lifecycle_manager") as mock_lifecycle:
            mock_messages_dao.get_by_id = AsyncMock(return_value=mock_draft)
            mock_messages_dao.get_by_id_and_user = AsyncMock(return_value=mock_draft)
            mock_messages_dao.mark_as_sent = AsyncMock(return_value={"id": "message-123", "status": "sent"})
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_user_manager.get_valid_gmail_credentials = AsyncMock(
                return_value=("access_token", "user@gmail.com")
            )
            mock_gmail.send_email = AsyncMock(return_value=mock_gmail_result)
            mock_tracker.track_usage = AsyncMock()
            mock_lifecycle.record_outreach = AsyncMock()

            result = await manager.send_draft("user-123", "message-123")

            assert result["status"] == "sent"

    @pytest.mark.asyncio
    async def test_send_draft_not_a_draft(self):
        """Test sending already-sent message raises ValidationException"""
        manager = MessageManager()
        mock_message = create_mock_message(status="sent")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ValidationException, match="not a draft"):
                await manager.send_draft("user-123", "message-123")


class TestMessageManagerGetConversation:
    """Test get_conversation functionality"""

    @pytest.mark.asyncio
    async def test_get_conversation_success(self):
        """Test getting conversation with a contact"""
        manager = MessageManager()
        mock_messages = [
            create_mock_message(message_id="msg-1", direction="sent"),
            create_mock_message(message_id="msg-2", direction="received"),
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_conversation_with_contact = AsyncMock(return_value=mock_messages)

            result = await manager.get_conversation("user-123", "contact-123")

            assert len(result) == 2
            mock_dao.get_conversation_with_contact.assert_called_once_with(
                user_id="user-123", contact_id="contact-123"
            )

    @pytest.mark.asyncio
    async def test_get_conversation_empty_contact_id(self):
        """Test getting conversation with empty contact ID raises ValidationException"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.get_conversation("user-123", "")

    @pytest.mark.asyncio
    async def test_get_conversation_whitespace_contact_id(self):
        """Test getting conversation with whitespace contact ID raises ValidationException"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.get_conversation("user-123", "   ")


class TestMessageManagerDraftCRUD:
    """Test draft create/update/delete functionality"""

    @pytest.mark.asyncio
    async def test_create_draft_success(self):
        """Test creating a draft message"""
        manager = MessageManager()
        mock_contact = create_mock_contact()
        mock_credentials = {"gmail_email": "user@gmail.com"}
        mock_draft = create_mock_message(message_id="draft-123", status="draft")

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.outreach.message_manager.user_manager") as mock_user_manager:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_user_manager.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_messages_dao.get_draft_for_contact = AsyncMock(return_value=None)
            mock_messages_dao.create_message = AsyncMock(return_value=mock_draft)

            result = await manager.create_draft(
                user_id="user-123",
                company_id="company-123",
                contact_id="contact-123",
                subject="Hello",
                body="Test body",
                message_type="cold_outreach",
            )

            assert result["action"] == "created"
            assert result["draft"]["status"] == "draft"

    @pytest.mark.asyncio
    async def test_update_draft_success(self):
        """Test updating a draft message"""
        manager = MessageManager()
        mock_message = create_mock_message(status="draft")
        mock_updated = {
            "id": "draft-123",
            "subject": "Updated Subject",
            "status": "draft",
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao:
            mock_messages_dao.get_by_id_and_user = AsyncMock(return_value=mock_message)
            mock_messages_dao.update_message_with_user_check = AsyncMock(return_value=mock_updated)

            result = await manager.update_draft(
                user_id="user-123",
                message_id="draft-123",
                data={"subject": "Updated Subject"},
            )

            assert result["subject"] == "Updated Subject"
            mock_messages_dao.update_message_with_user_check.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_draft_success(self):
        """Test deleting a draft message"""
        manager = MessageManager()
        mock_message = create_mock_message(status="draft")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao:
            mock_messages_dao.get_by_id_and_user = AsyncMock(return_value=mock_message)
            mock_messages_dao.delete_message_with_user_check = AsyncMock(return_value=True)

            result = await manager.delete_draft("user-123", "draft-123")

            assert result is True
            mock_messages_dao.delete_message_with_user_check.assert_called_once()
