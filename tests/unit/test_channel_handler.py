"""
Contract tests for ChannelHandler protocol.

Any ChannelHandler implementation must pass these tests.
Tests use mocked external dependencies (Gmail, credentials).

Mocking Strategy:
- Mock gmail_client (no real Gmail calls)
- Mock user_manager (no real credential decryption)
"""

import pytest
from unittest.mock import AsyncMock, patch

from melting.core.outreach.channels.protocol import (
    Attachment,
    ChannelHandler,
    InboundMessage,
    SendResult,
)
from melting.core.outreach.channels.email_handler import EmailChannelHandler


@pytest.fixture
def email_handler():
    return EmailChannelHandler()


@pytest.fixture
def mock_credentials():
    with patch("melting.core.outreach.channels.email_handler.user_manager") as mock:
        mock.get_valid_gmail_credentials = AsyncMock(
            return_value=("test_access_token", "sender@gmail.com")
        )
        yield mock


@pytest.fixture
def mock_gmail():
    with patch("melting.core.outreach.channels.email_handler.gmail_client") as mock:
        mock.send_email = AsyncMock(return_value={
            "gmail_message_id": "msg_123",
            "gmail_thread_id": "thread_456",
            "labels": ["SENT"],
        })
        mock.list_messages = AsyncMock(return_value=[])
        mock.get_message = AsyncMock(return_value={})
        mock.parse_message_headers.return_value = {
            "from": "contact@example.com",
            "subject": "Re: Hello",
        }
        mock.parse_message_body.return_value = "Reply body"
        yield mock


class TestCheckAuth:
    """Contract: check_auth returns True or raises on failure."""

    @pytest.mark.asyncio
    async def test_check_auth_returns_true_with_valid_credentials(
        self, email_handler, mock_credentials
    ):
        result = await email_handler.check_auth("user_123")
        assert result is True
        mock_credentials.get_valid_gmail_credentials.assert_called_once_with("user_123")

    @pytest.mark.asyncio
    async def test_check_auth_raises_when_no_credentials(self, email_handler):
        from melting.core.exceptions import ValidationException

        with patch("melting.core.outreach.channels.email_handler.user_manager") as mock:
            mock.get_valid_gmail_credentials = AsyncMock(
                side_effect=ValidationException("Gmail not connected")
            )
            with pytest.raises(ValidationException):
                await email_handler.check_auth("user_123")


class TestSend:
    """Contract: send returns SendResult with external IDs."""

    @pytest.mark.asyncio
    async def test_send_returns_send_result(
        self, email_handler, mock_credentials, mock_gmail
    ):
        result = await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject="Hello",
            body="Test body",
        )

        assert isinstance(result, SendResult)
        assert result.external_message_id == "msg_123"
        assert result.external_thread_id == "thread_456"

    @pytest.mark.asyncio
    async def test_send_passes_thread_id_for_replies(
        self, email_handler, mock_credentials, mock_gmail
    ):
        await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject="Re: Hello",
            body="Reply body",
            thread_id="existing_thread",
        )

        mock_gmail.send_email.assert_called_once()
        call_kwargs = mock_gmail.send_email.call_args[1]
        assert call_kwargs["thread_id"] == "existing_thread"

    @pytest.mark.asyncio
    async def test_send_passes_attachments(
        self, email_handler, mock_credentials, mock_gmail
    ):
        attachment = Attachment(
            filename="resume.pdf",
            data=b"pdf content",
            content_type="application/pdf",
        )

        await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject="Hello",
            body="See attached",
            attachments=[attachment],
        )

        call_kwargs = mock_gmail.send_email.call_args[1]
        assert call_kwargs["attachments"] == [
            {
                "filename": "resume.pdf",
                "data": b"pdf content",
                "content_type": "application/pdf",
            }
        ]

    @pytest.mark.asyncio
    async def test_send_without_attachments_passes_none(
        self, email_handler, mock_credentials, mock_gmail
    ):
        await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject="Hello",
            body="No attachments",
        )

        call_kwargs = mock_gmail.send_email.call_args[1]
        assert call_kwargs["attachments"] is None

    @pytest.mark.asyncio
    async def test_send_uses_empty_string_for_none_subject(
        self, email_handler, mock_credentials, mock_gmail
    ):
        await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject=None,
            body="No subject",
        )

        call_kwargs = mock_gmail.send_email.call_args[1]
        assert call_kwargs["subject"] == ""

    @pytest.mark.asyncio
    async def test_send_gets_credentials_for_user(
        self, email_handler, mock_credentials, mock_gmail
    ):
        await email_handler.send(
            user_id="user_123",
            to="recipient@example.com",
            subject="Hello",
            body="Test",
        )

        mock_credentials.get_valid_gmail_credentials.assert_called_once_with("user_123")
        call_kwargs = mock_gmail.send_email.call_args[1]
        assert call_kwargs["access_token"] == "test_access_token"
        assert call_kwargs["from_email"] == "sender@gmail.com"


class TestPollInbox:
    """Contract: poll_inbox returns list of InboundMessage."""

    @pytest.mark.asyncio
    async def test_poll_inbox_returns_empty_when_no_messages(
        self, email_handler, mock_credentials, mock_gmail
    ):
        mock_gmail.list_messages = AsyncMock(return_value=[])

        result = await email_handler.poll_inbox(
            user_id="user_123",
            thread_ids=["thread_1"],
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_poll_inbox_returns_inbound_messages(
        self, email_handler, mock_credentials, mock_gmail
    ):
        mock_gmail.list_messages = AsyncMock(return_value=[
            {"id": "msg_a", "threadId": "thread_1"},
        ])
        mock_gmail.get_message = AsyncMock(return_value={"id": "msg_a"})
        mock_gmail.parse_message_headers.return_value = {
            "from": "contact@example.com",
            "subject": "Re: Hello",
        }
        mock_gmail.parse_message_body.return_value = "Reply body"

        result = await email_handler.poll_inbox(
            user_id="user_123",
            thread_ids=["thread_1"],
        )

        assert len(result) == 1
        msg = result[0]
        assert isinstance(msg, InboundMessage)
        assert msg.external_message_id == "msg_a"
        assert msg.external_thread_id == "thread_1"
        assert msg.from_address == "contact@example.com"
        assert msg.subject == "Re: Hello"
        assert msg.body == "Reply body"

    @pytest.mark.asyncio
    async def test_poll_inbox_filters_by_thread_ids(
        self, email_handler, mock_credentials, mock_gmail
    ):
        mock_gmail.list_messages = AsyncMock(return_value=[
            {"id": "msg_a", "threadId": "thread_1"},
            {"id": "msg_b", "threadId": "thread_other"},
        ])
        mock_gmail.get_message = AsyncMock(return_value={"id": "msg_a"})
        mock_gmail.parse_message_headers.return_value = {
            "from": "contact@example.com",
            "subject": "Re: Hello",
        }
        mock_gmail.parse_message_body.return_value = "Reply"

        result = await email_handler.poll_inbox(
            user_id="user_123",
            thread_ids=["thread_1"],
        )

        assert len(result) == 1
        assert result[0].external_thread_id == "thread_1"

    @pytest.mark.asyncio
    async def test_poll_inbox_skips_own_messages(
        self, email_handler, mock_credentials, mock_gmail
    ):
        mock_gmail.list_messages = AsyncMock(return_value=[
            {"id": "msg_a", "threadId": "thread_1"},
        ])
        mock_gmail.get_message = AsyncMock(return_value={"id": "msg_a"})
        mock_gmail.parse_message_headers.return_value = {
            "from": "sender@gmail.com",
            "subject": "Hello",
        }

        result = await email_handler.poll_inbox(
            user_id="user_123",
            thread_ids=["thread_1"],
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_poll_inbox_truncates_long_bodies(
        self, email_handler, mock_credentials, mock_gmail
    ):
        long_body = "x" * 10000

        mock_gmail.list_messages = AsyncMock(return_value=[
            {"id": "msg_a", "threadId": "thread_1"},
        ])
        mock_gmail.get_message = AsyncMock(return_value={"id": "msg_a"})
        mock_gmail.parse_message_headers.return_value = {
            "from": "contact@example.com",
            "subject": "Re: Hello",
        }
        mock_gmail.parse_message_body.return_value = long_body

        result = await email_handler.poll_inbox(
            user_id="user_123",
            thread_ids=["thread_1"],
        )

        assert len(result[0].body) == 5000


class TestProtocolConformance:
    """Verify EmailChannelHandler satisfies ChannelHandler protocol."""

    def test_email_handler_has_check_auth(self):
        handler = EmailChannelHandler()
        assert hasattr(handler, "check_auth")
        assert callable(handler.check_auth)

    def test_email_handler_has_send(self):
        handler = EmailChannelHandler()
        assert hasattr(handler, "send")
        assert callable(handler.send)

    def test_email_handler_has_poll_inbox(self):
        handler = EmailChannelHandler()
        assert hasattr(handler, "poll_inbox")
        assert callable(handler.poll_inbox)

    def test_email_handler_is_channel_handler(self):
        handler: ChannelHandler = EmailChannelHandler()
        assert handler is not None
