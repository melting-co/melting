"""Module tests for EmailService"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from melting.core.outreach.email_service import email_service
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestEmailServiceSending:
    """Tests for email sending methods"""

    @pytest.mark.asyncio
    async def test_send_email(self):
        """Test sending email via Gmail"""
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

        with patch("melting.core.outreach.email_service.user_manager") as mock_user_manager, \
             patch("melting.core.outreach.email_service.gmail_client") as mock_gmail_client, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_dao, \
             patch("melting.core.outreach.email_service.gmail_usage_tracker") as mock_tracker:

            mock_user_manager.get_valid_gmail_credentials = AsyncMock(
                return_value=("valid_access_token", "sender@gmail.com")
            )
            mock_gmail_client.send_email = AsyncMock(return_value=mock_gmail_result)
            mock_dao.create_message = AsyncMock(return_value=mock_message)
            mock_tracker.track_usage = AsyncMock()

            result = await email_service.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test Subject",
                body="Test body"
            )

            assert result == mock_message
            mock_user_manager.get_valid_gmail_credentials.assert_called_once_with("user-123")
            mock_gmail_client.send_email.assert_called_once()
            mock_dao.create_message.assert_called_once()
            mock_tracker.track_usage.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_missing_to_email(self):
        """Test sending email without recipient raises error"""
        with pytest.raises(ValidationException, match="Recipient email"):
            await email_service.send_email(
                user_id="user-123",
                to_email="",
                subject="Test",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_subject(self):
        """Test sending email without subject raises error"""
        with pytest.raises(ValidationException, match="Subject"):
            await email_service.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_body(self):
        """Test sending email without body raises error"""
        with pytest.raises(ValidationException, match="body"):
            await email_service.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test",
                body=""
            )

    @pytest.mark.asyncio
    async def test_send_from_template(self):
        """Test sending email using template"""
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
             patch("melting.core.outreach.template_renderer.template_renderer") as mock_renderer, \
             patch.object(email_service, "send_email", new_callable=AsyncMock) as mock_send:

            mock_contacts.get_by_id = AsyncMock(return_value=mock_contact)
            mock_renderer.render_template = AsyncMock(return_value=mock_rendered)
            mock_send.return_value = mock_message

            result = await email_service.send_from_template(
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
        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await email_service.send_from_template(
                    user_id="user-123",
                    contact_id="nonexistent",
                    template_id="cold_outreach"
                )

    @pytest.mark.asyncio
    async def test_send_from_template_contact_no_email(self):
        """Test sending template email to contact without email raises error"""
        mock_contact = {
            "id": "contact-123",
            "email": None,
            "first_name": "Jane",
            "last_name": "Doe"
        }

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="email address"):
                await email_service.send_from_template(
                    user_id="user-123",
                    contact_id="contact-123",
                    template_id="cold_outreach"
                )


class TestUserManagerGmailCredentials:
    """Tests for Gmail credential management in UserManager"""

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_not_expired(self):
        """Test getting valid credentials when token not expired"""
        from melting.core.users.user_manager import UserManager
        manager = UserManager()

        mock_credentials = {
            "access_token_encrypted": b"encrypted_token",
            "refresh_token_encrypted": b"encrypted_refresh",
            "expires_at": datetime.now() + timedelta(hours=1),
            "gmail_email": "user@gmail.com"
        }

        with patch("melting.core.users.user_manager.users_dao") as mock_users, \
             patch("melting.core.users.user_manager.decrypt_token") as mock_decrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_decrypt.return_value = "decrypted_access_token"

            access_token, gmail_email = await manager.get_valid_gmail_credentials("user-123")

            assert access_token == "decrypted_access_token"
            assert gmail_email == "user@gmail.com"
            mock_decrypt.assert_called_once_with(b"encrypted_token")

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_expired_refreshes(self):
        """Test that expired token triggers refresh"""
        from melting.core.users.user_manager import UserManager
        manager = UserManager()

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

        with patch("melting.core.users.user_manager.users_dao") as mock_users, \
             patch("melting.core.users.user_manager.gmail_client") as mock_gmail, \
             patch("melting.core.users.user_manager.decrypt_token") as mock_decrypt, \
             patch("melting.core.users.user_manager.encrypt_token") as mock_encrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_users.update_gmail_access_token = AsyncMock()
            mock_gmail.refresh_access_token = AsyncMock(return_value=mock_new_tokens)
            mock_decrypt.return_value = "decrypted_refresh_token"
            mock_encrypt.return_value = b"new_encrypted_token"

            access_token, gmail_email = await manager.get_valid_gmail_credentials("user-123")

            assert access_token == "new_access_token"
            assert gmail_email == "user@gmail.com"
            mock_gmail.refresh_access_token.assert_called_once_with("decrypted_refresh_token")
            mock_users.update_gmail_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_not_connected(self):
        """Test getting credentials when Gmail not connected raises error"""
        from melting.core.users.user_manager import UserManager
        manager = UserManager()

        with patch("melting.core.users.user_manager.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Gmail not connected"):
                await manager.get_valid_gmail_credentials("user-123")
