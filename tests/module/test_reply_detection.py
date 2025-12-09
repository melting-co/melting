"""Module tests for reply detection functionality"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from melting.core.message_manager import MessageManager
from melting.connectors.gmail_client import GmailClient


class TestGmailClientReading:
    """Tests for GmailClient message reading methods"""

    @pytest.mark.asyncio
    async def test_list_messages(self):
        """Test listing messages with query"""
        client = GmailClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "messages": [
                {"id": "msg1", "threadId": "thread1"},
                {"id": "msg2", "threadId": "thread2"}
            ]
        }

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )

            messages = await client.list_messages(
                access_token="test_token",
                query="from:test@example.com",
                max_results=50
            )

            assert len(messages) == 2
            assert messages[0]["id"] == "msg1"
            assert messages[1]["id"] == "msg2"

    @pytest.mark.asyncio
    async def test_list_messages_empty(self):
        """Test listing messages returns empty list when no matches"""
        client = GmailClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )

            messages = await client.list_messages(
                access_token="test_token",
                query="from:nobody@example.com"
            )

            assert messages == []

    @pytest.mark.asyncio
    async def test_get_message(self):
        """Test getting a single message"""
        client = GmailClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "id": "msg123",
            "threadId": "thread123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "sender@example.com"},
                    {"name": "Subject", "value": "Test Subject"}
                ]
            }
        }

        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )

            message = await client.get_message(
                access_token="test_token",
                message_id="msg123"
            )

            assert message["id"] == "msg123"
            assert message["threadId"] == "thread123"

    def test_parse_message_headers(self):
        """Test parsing headers from Gmail message"""
        client = GmailClient()

        message = {
            "payload": {
                "headers": [
                    {"name": "From", "value": "Jane Doe <jane@example.com>"},
                    {"name": "To", "value": "user@gmail.com"},
                    {"name": "Subject", "value": "Re: Hello"},
                    {"name": "Date", "value": "Mon, 1 Jan 2024 10:00:00 -0800"},
                    {"name": "Message-ID", "value": "<abc123@mail.example.com>"}
                ]
            }
        }

        headers = client.parse_message_headers(message)

        assert headers["from"] == "Jane Doe <jane@example.com>"
        assert headers["to"] == "user@gmail.com"
        assert headers["subject"] == "Re: Hello"
        assert headers["date"] == "Mon, 1 Jan 2024 10:00:00 -0800"
        assert "message-id" not in headers  # Only extracts from, to, subject, date

    def test_parse_message_body_simple(self):
        """Test parsing body from simple message"""
        client = GmailClient()

        import base64
        body_text = "Hello, this is a test message."
        encoded_body = base64.urlsafe_b64encode(body_text.encode()).decode()

        message = {
            "payload": {
                "body": {
                    "data": encoded_body
                }
            }
        }

        body = client.parse_message_body(message)

        assert body == body_text

    def test_parse_message_body_multipart(self):
        """Test parsing body from multipart message"""
        client = GmailClient()

        import base64
        body_text = "Plain text content"
        encoded_body = base64.urlsafe_b64encode(body_text.encode()).decode()

        message = {
            "payload": {
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": encoded_body}
                    },
                    {
                        "mimeType": "text/html",
                        "body": {"data": "html_content"}
                    }
                ]
            }
        }

        body = client.parse_message_body(message)

        assert body == body_text

    def test_parse_message_body_empty(self):
        """Test parsing body returns empty string when no body"""
        client = GmailClient()

        message = {"payload": {}}

        body = client.parse_message_body(message)

        assert body == ""


class TestMessageManagerReplyDetection:
    """Tests for MessageManager reply detection"""

    @pytest.mark.asyncio
    async def test_check_for_replies_no_sent_messages(self):
        """Test check_for_replies when user hasn't sent any messages"""
        manager = MessageManager()

        with patch.object(manager, "_get_valid_access_token", new_callable=AsyncMock) as mock_token, \
             patch.object(manager, "get_gmail_email", new_callable=AsyncMock) as mock_email, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:

            mock_token.return_value = "valid_token"
            mock_email.return_value = "user@gmail.com"
            mock_dao.get_user_messages = AsyncMock(return_value=[])

            result = await manager.check_for_replies("user-123")

            assert result["new_replies"] == 0
            assert result["contacts_responded"] == 0
            assert result["messages"] == []

    @pytest.mark.asyncio
    async def test_check_for_replies_finds_new_reply(self):
        """Test check_for_replies finds and processes new reply"""
        manager = MessageManager()

        # Mock sent message to a contact
        sent_messages = [{
            "to_email": "contact@example.com",
            "contact_id": "contact-123"
        }]

        # Mock Gmail response
        gmail_messages = [{"id": "gmail-msg-1", "threadId": "thread-1"}]

        gmail_full_message = {
            "id": "gmail-msg-1",
            "threadId": "thread-1",
            "internalDate": "1704067200000",  # 2024-01-01 00:00:00
            "payload": {
                "headers": [
                    {"name": "From", "value": "contact@example.com"},
                    {"name": "Subject", "value": "Re: Hello"}
                ],
                "body": {"data": "SGVsbG8gdGhlcmU="}  # "Hello there" base64
            }
        }

        created_message = {
            "id": "msg-uuid-1",
            "contact_id": "contact-123",
            "direction": "received"
        }

        with patch.object(manager, "_get_valid_access_token", new_callable=AsyncMock) as mock_token, \
             patch.object(manager, "get_gmail_email", new_callable=AsyncMock) as mock_email, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_relations, \
             patch("melting.core.message_manager.gmail_usage_tracker") as mock_tracker:

            mock_token.return_value = "valid_token"
            mock_email.return_value = "user@gmail.com"
            mock_messages_dao.get_user_messages = AsyncMock(return_value=sent_messages)
            mock_messages_dao.get_by_gmail_message_id = AsyncMock(return_value=None)
            mock_messages_dao.create_message = AsyncMock(return_value=created_message)
            mock_gmail.list_messages = AsyncMock(return_value=gmail_messages)
            mock_gmail.get_message = AsyncMock(return_value=gmail_full_message)
            mock_gmail.parse_message_headers = GmailClient().parse_message_headers
            mock_gmail.parse_message_body = GmailClient().parse_message_body
            mock_contacts_dao.get_by_id = AsyncMock(return_value={"company_id": "company-123"})
            mock_relations.update_contact_tracking = AsyncMock()
            # Mocks for company_pipeline_manager.maybe_advance_company_status
            mock_relations.get_company_tracking = AsyncMock(return_value={"status": "outreach_started"})
            mock_relations.get_user_contacts_at_company = AsyncMock(return_value=[{"status": "responded"}])
            mock_relations.update_company_status = AsyncMock(return_value={})
            mock_tracker.track_usage = AsyncMock()

            result = await manager.check_for_replies("user-123")

            assert result["new_replies"] == 1
            assert result["contacts_responded"] == 1
            mock_messages_dao.create_message.assert_called_once()
            mock_relations.update_contact_tracking.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_for_replies_skips_existing_message(self):
        """Test check_for_replies skips messages already in database"""
        manager = MessageManager()

        sent_messages = [{
            "to_email": "contact@example.com",
            "contact_id": "contact-123"
        }]

        gmail_messages = [{"id": "gmail-msg-1", "threadId": "thread-1"}]

        existing_message = {"id": "already-exists", "gmail_message_id": "gmail-msg-1"}

        with patch.object(manager, "_get_valid_access_token", new_callable=AsyncMock) as mock_token, \
             patch.object(manager, "get_gmail_email", new_callable=AsyncMock) as mock_email, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.message_manager.gmail_usage_tracker") as mock_tracker:

            mock_token.return_value = "valid_token"
            mock_email.return_value = "user@gmail.com"
            mock_messages_dao.get_user_messages = AsyncMock(return_value=sent_messages)
            mock_messages_dao.get_by_gmail_message_id = AsyncMock(return_value=existing_message)
            mock_gmail.list_messages = AsyncMock(return_value=gmail_messages)
            mock_tracker.track_usage = AsyncMock()

            result = await manager.check_for_replies("user-123")

            assert result["new_replies"] == 0
            # Should not call get_message since we found existing
            mock_gmail.get_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_process_incoming_message_extracts_email_from_header(self):
        """Test that email is correctly extracted from 'Name <email>' format"""
        manager = MessageManager()

        gmail_message = {
            "id": "msg-1",
            "threadId": "thread-1",
            "internalDate": "1704067200000",
            "payload": {
                "headers": [
                    {"name": "From", "value": "Jane Doe <jane@example.com>"},
                    {"name": "Subject", "value": "Re: Hello"}
                ],
                "body": {"data": "SGVsbG8="}
            }
        }

        contact_email_to_id = {"jane@example.com": "contact-123"}

        created_message = {"id": "msg-uuid", "contact_id": "contact-123"}

        with patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages:

            mock_gmail.parse_message_headers = GmailClient().parse_message_headers
            mock_gmail.parse_message_body = GmailClient().parse_message_body
            mock_contacts.get_by_id = AsyncMock(return_value={"company_id": "company-1"})
            mock_messages.create_message = AsyncMock(return_value=created_message)

            result = await manager._process_incoming_message(
                user_id="user-123",
                user_email="user@gmail.com",
                gmail_message=gmail_message,
                contact_email_to_id=contact_email_to_id
            )

            assert result is not None
            assert result["contact_id"] == "contact-123"

            # Verify the from_email was correctly extracted
            call_args = mock_messages.create_message.call_args[0][0]
            assert call_args["from_email"] == "jane@example.com"

    @pytest.mark.asyncio
    async def test_process_incoming_message_handles_error(self):
        """Test that _process_incoming_message returns None on error"""
        manager = MessageManager()

        gmail_message = {"id": "msg-1", "payload": {}}

        with patch("melting.connectors.gmail_client.gmail_client") as mock_gmail:
            mock_gmail.parse_message_headers.side_effect = Exception("Parse error")

            result = await manager._process_incoming_message(
                user_id="user-123",
                user_email="user@gmail.com",
                gmail_message=gmail_message,
                contact_email_to_id={}
            )

            assert result is None
