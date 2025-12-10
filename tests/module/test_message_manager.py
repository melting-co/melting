"""Module tests for MessageManager"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from melting.core.messages.message_manager import MessageManager
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestMessageManagerSending:
    """Tests for email sending methods"""

    @pytest.mark.asyncio
    async def test_send_email(self):
        """Test sending email via Gmail"""
        manager = MessageManager()

        mock_gmail_result = {
            "gmail_message_id": "msg_123",
            "gmail_thread_id": "thread_123",
            "labels": ["SENT"]
        }

        mock_message = {
            "id": "message-uuid",
            "user_id": "user-123",
            "to_email": "recipient@example.com",
            "subject": "Test Subject"
        }

        with patch("melting.core.messages.message_manager.gmail_service") as mock_gmail_service, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_dao, \
             patch("melting.core.messages.message_manager.gmail_usage_tracker") as mock_tracker:

            mock_gmail_service.get_valid_access_token = AsyncMock(return_value="valid_access_token")
            mock_gmail_service.get_gmail_email = AsyncMock(return_value="sender@gmail.com")
            mock_gmail_service.send_email = AsyncMock(return_value=mock_gmail_result)
            mock_dao.create_message = AsyncMock(return_value=mock_message)
            mock_tracker.track_usage = AsyncMock()

            result = await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test Subject",
                body="Test body"
            )

            assert result == mock_message
            mock_gmail_service.send_email.assert_called_once()
            mock_dao.create_message.assert_called_once()
            mock_tracker.track_usage.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_missing_to_email(self):
        """Test sending email without recipient raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Recipient email"):
            await manager.send_email(
                user_id="user-123",
                to_email="",
                subject="Test",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_subject(self):
        """Test sending email without subject raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Subject"):
            await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_body(self):
        """Test sending email without body raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="body"):
            await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test",
                body=""
            )

    @pytest.mark.asyncio
    async def test_send_from_template(self):
        """Test sending email using template"""
        manager = MessageManager()

        mock_contact = {
            "id": "contact-123",
            "email": "jane@example.com",
            "first_name": "Jane",
            "last_name": "Doe",
            "company_id": "company-123"
        }

        mock_rendered = {
            "subject": "Hello Jane",
            "body": "Hi Jane, this is a test.",
            "template_id": "cold_outreach"
        }

        mock_message = {"id": "message-uuid"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts, \
             patch("melting.core.templates.template_renderer.template_renderer") as mock_renderer, \
             patch.object(manager, "send_email", new_callable=AsyncMock) as mock_send:

            mock_contacts.get_by_id = AsyncMock(return_value=mock_contact)
            mock_renderer.render_template = AsyncMock(return_value=mock_rendered)
            mock_send.return_value = mock_message

            result = await manager.send_from_template(
                user_id="user-123",
                contact_id="contact-123",
                template_id="cold_outreach"
            )

            assert result == mock_message
            mock_renderer.render_template.assert_called_once()
            mock_send.assert_called_once_with(
                user_id="user-123",
                to_email="jane@example.com",
                subject="Hello Jane",
                body="Hi Jane, this is a test.",
                contact_id="contact-123",
                company_id="company-123",
                template_id="cold_outreach"
            )

    @pytest.mark.asyncio
    async def test_send_from_template_contact_not_found(self):
        """Test sending template email to non-existent contact raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.send_from_template(
                    user_id="user-123",
                    contact_id="nonexistent",
                    template_id="cold_outreach"
                )

    @pytest.mark.asyncio
    async def test_send_from_template_contact_no_email(self):
        """Test sending template email to contact without email raises error"""
        manager = MessageManager()

        mock_contact = {
            "id": "contact-123",
            "email": None,
            "first_name": "Jane",
            "last_name": "Doe"
        }

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="email address"):
                await manager.send_from_template(
                    user_id="user-123",
                    contact_id="contact-123",
                    template_id="cold_outreach"
                )


class TestMessageManagerRetrieval:
    """Tests for message retrieval methods"""

    @pytest.mark.asyncio
    async def test_get_message(self):
        """Test getting a message by ID"""
        manager = MessageManager()

        mock_message = {
            "id": "message-123",
            "user_id": "user-123",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            result = await manager.get_message(
                user_id="user-123",
                message_id="message-123"
            )

            assert result == mock_message

    @pytest.mark.asyncio
    async def test_get_message_not_found(self):
        """Test getting non-existent message raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_message(
                    user_id="user-123",
                    message_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_get_message_wrong_user(self):
        """Test getting message belonging to different user raises error"""
        manager = MessageManager()

        mock_message = {
            "id": "message-123",
            "user_id": "other-user",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_message(
                    user_id="user-123",
                    message_id="message-123"
                )

    @pytest.mark.asyncio
    async def test_get_messages(self):
        """Test getting messages with filters"""
        manager = MessageManager()

        mock_messages = [
            {"id": "msg-1", "subject": "Test 1"},
            {"id": "msg-2", "subject": "Test 2"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_user_messages = AsyncMock(return_value=mock_messages)

            result = await manager.get_messages(
                user_id="user-123",
                direction="sent",
                limit=10
            )

            assert result["messages"] == mock_messages
            assert result["count"] == 2
            assert result["limit"] == 10
            mock_dao.get_user_messages.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_conversation(self):
        """Test getting conversation with contact"""
        manager = MessageManager()

        mock_messages = [
            {"id": "msg-1", "direction": "sent"},
            {"id": "msg-2", "direction": "received"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_conversation_with_contact = AsyncMock(return_value=mock_messages)

            result = await manager.get_conversation(
                user_id="user-123",
                contact_id="contact-123"
            )

            assert result == mock_messages

    @pytest.mark.asyncio
    async def test_get_conversation_empty_contact_id(self):
        """Test getting conversation with empty contact ID raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException):
            await manager.get_conversation(
                user_id="user-123",
                contact_id=""
            )


class TestMessageManagerTokenManagement:
    """Tests for token management methods (via gmail_service)"""

    @pytest.mark.asyncio
    async def test_get_valid_access_token_not_expired(self):
        """Test getting valid access token when not expired"""
        from melting.core.messages.gmail_service import GmailService
        service = GmailService()

        mock_credentials = {
            "access_token_encrypted": b"encrypted_token",
            "refresh_token_encrypted": b"encrypted_refresh",
            "expires_at": datetime.now() + timedelta(hours=1),
            "gmail_email": "user@gmail.com"
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.core.messages.gmail_service.decrypt_token") as mock_decrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_decrypt.return_value = "decrypted_access_token"

            result = await service.get_valid_access_token("user-123")

            assert result == "decrypted_access_token"
            mock_decrypt.assert_called_once_with(b"encrypted_token")

    @pytest.mark.asyncio
    async def test_get_valid_access_token_expired_refreshes(self):
        """Test that expired token triggers refresh"""
        from melting.core.messages.gmail_service import GmailService
        service = GmailService()

        mock_credentials = {
            "access_token_encrypted": b"encrypted_token",
            "refresh_token_encrypted": b"encrypted_refresh",
            "expires_at": datetime.now() - timedelta(minutes=1),  # Expired
            "gmail_email": "user@gmail.com"
        }

        mock_new_tokens = {
            "access_token": "new_access_token",
            "expires_at": datetime.now() + timedelta(hours=1)
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.messages.gmail_service.decrypt_token") as mock_decrypt, \
             patch("melting.core.messages.gmail_service.encrypt_token") as mock_encrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_users.update_gmail_access_token = AsyncMock()
            mock_gmail.refresh_access_token = AsyncMock(return_value=mock_new_tokens)
            mock_decrypt.return_value = "decrypted_refresh_token"
            mock_encrypt.return_value = b"new_encrypted_token"

            result = await service.get_valid_access_token("user-123")

            assert result == "new_access_token"
            mock_gmail.refresh_access_token.assert_called_once_with("decrypted_refresh_token")
            mock_users.update_gmail_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_valid_access_token_not_connected(self):
        """Test getting token when Gmail not connected raises error"""
        from melting.core.messages.gmail_service import GmailService
        service = GmailService()

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Gmail not connected"):
                await service.get_valid_access_token("user-123")

    @pytest.mark.asyncio
    async def test_get_gmail_email(self):
        """Test getting Gmail email address"""
        from melting.core.messages.gmail_service import GmailService
        service = GmailService()

        mock_credentials = {
            "gmail_email": "user@gmail.com"
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)

            result = await service.get_gmail_email("user-123")

            assert result == "user@gmail.com"

    @pytest.mark.asyncio
    async def test_get_gmail_email_not_connected(self):
        """Test getting Gmail email when not connected returns None"""
        from melting.core.messages.gmail_service import GmailService
        service = GmailService()

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=None)

            result = await service.get_gmail_email("user-123")

            assert result is None
