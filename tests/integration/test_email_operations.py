"""
Tests for outreach_manager email operations

Tests email sending, drafts, and message queries via OutreachManager.

Mocking Strategy:
- Real DB (outreach_messages_dao, users_dao use test database)
- Mock gmail_client and user_manager at EmailChannelHandler level (no real Gmail)
"""
import pytest
from unittest.mock import AsyncMock, patch

from melting.core.outreach.channels.protocol import InboundMessage
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.exceptions import ValidationException, ResourceNotFoundException



class TestSendEmail:
    """Tests for email sending via channel dispatch."""

    @pytest.mark.asyncio
    async def test_send_email_success(self, user_with_gmail, contact_with_email, mock_channel_send):
        from melting.core.outreach.outreach_manager import outreach_manager

        draft = await outreach_manager._create_draft_record(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Hello!",
            body="This is a test email.",
        )

        result = await outreach_manager._send_via_channel(
            user_id=user_with_gmail.id,
            draft_id=draft.id,
        )

        assert result.status == "sent"
        assert result.external_message_id == "msg_abc123"
        mock_channel_send["gmail"].send_email.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_creates_record(self, user_with_gmail, contact_with_email, mock_channel_send):
        from melting.core.outreach.outreach_manager import outreach_manager

        draft = await outreach_manager._create_draft_record(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Test",
            body="Body",
        )

        result = await outreach_manager._send_via_channel(
            user_id=user_with_gmail.id,
            draft_id=draft.id,
        )

        message = await outreach_messages_dao.get_by_id(result.id)
        assert message is not None
        assert message.status == "sent"
        assert message.external_message_id == "msg_abc123"

    @pytest.mark.asyncio
    async def test_send_email_contact_no_email(self, user_with_gmail, contact_without_email, mock_channel_send):
        from melting.core.outreach.outreach_manager import outreach_manager

        draft = await outreach_manager._create_draft_record(
            user_id=user_with_gmail.id,
            contact_id=contact_without_email.id,
            subject="Test",
            body="Body",
        )

        with pytest.raises(ValidationException) as exc_info:
            await outreach_manager._send_via_channel(
                user_id=user_with_gmail.id,
                draft_id=draft.id,
            )

        assert "email" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_send_email_as_reply(self, user_with_gmail, contact_with_email, mock_channel_send):
        from melting.core.outreach.outreach_manager import outreach_manager

        draft = await outreach_manager._create_draft_record(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Re: Previous",
            body="Reply body",
        )

        await outreach_manager._send_via_channel(
            user_id=user_with_gmail.id,
            draft_id=draft.id,
            external_thread_id="existing_thread_123",
        )

        call_kwargs = mock_channel_send["gmail"].send_email.call_args.kwargs
        assert call_kwargs["thread_id"] == "existing_thread_123"


class TestSaveDraft:
    """Tests for draft management."""

    @pytest.mark.asyncio
    async def test_save_draft(self, user_with_gmail, contact_with_email, mock_channel_auth):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager._create_draft_record(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Draft Subject",
            body="Draft body",
        )

        assert result.status == "draft"
        assert result.subject == "Draft Subject"

    @pytest.mark.asyncio
    async def test_save_draft_updates_existing(self, user_with_gmail, contact_with_email, existing_draft):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.update_draft(
            user_id=user_with_gmail.id,
            message_id=existing_draft.id,
            subject="Updated Subject",
            body="Updated body",
        )

        assert result.subject == "Updated Subject"
        assert result.body == "Updated body"

    @pytest.mark.asyncio
    async def test_save_draft_no_email_connected(self, test_user, contact_with_email):
        """Draft without email connected raises ValidationException."""
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ValidationException):
            await outreach_manager._create_draft_record(
                user_id=test_user.id,
                contact_id=contact_with_email.id,
                subject="Test",
                body="Body",
            )

    @pytest.mark.asyncio
    async def test_send_draft(self, user_with_gmail, existing_draft, mock_channel_send):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager._send_via_channel(
            user_id=user_with_gmail.id,
            draft_id=existing_draft.id,
        )

        assert result.status == "sent"
        assert result.sent_at is not None

    @pytest.mark.asyncio
    async def test_send_draft_not_found(self, user_with_gmail, mock_channel_auth):
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ValidationException):
            await outreach_manager._send_via_channel(
                user_id=user_with_gmail.id,
                draft_id="00000000-0000-0000-0000-000000000000",
            )


class TestGetMessages:
    """Tests for message retrieval."""

    @pytest.mark.asyncio
    async def test_get_message(self, user_with_gmail, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_message(
            user_id=user_with_gmail.id,
            message_id=sent_message.id,
        )

        assert result is not None
        assert result.id == sent_message.id

    @pytest.mark.asyncio
    async def test_get_message_not_found(self, user_with_gmail):
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ResourceNotFoundException):
            await outreach_manager.get_message(
                user_id=user_with_gmail.id,
                message_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_get_conversation(self, user_with_gmail, contact_with_email, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        await outreach_messages_dao.create(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Follow up",
            body="Following up...",
            channel="email",
            direction="outbound",
            status="sent",
        )

        result = await outreach_manager.get_conversation_messages(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
        )

        assert len(result) >= 2
        message_ids = [msg.id for msg in result]
        assert sent_message.id in message_ids

    @pytest.mark.asyncio
    async def test_list_drafts(self, user_with_gmail, contact_with_email, sent_message, existing_draft):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_all_drafts(
            user_id=user_with_gmail.id,
        )

        assert all(m.status == "draft" for m in result)

    @pytest.mark.asyncio
    async def test_get_drafts_for_contact(self, user_with_gmail, contact_with_email, existing_draft):
        result = await outreach_messages_dao.get_user_messages(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            status="draft",
        )

        assert len(result) >= 1
        assert all(m.status == "draft" for m in result)


class TestMessageStatus:
    """Tests for message status tracking."""

    @pytest.mark.asyncio
    async def test_mark_delivered(self, user_with_gmail, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.mark_delivered(message_id=sent_message.id, user_id=user_with_gmail.id)

        assert result.status == "delivered"
        assert result.delivered_at is not None

    @pytest.mark.asyncio
    async def test_mark_opened(self, user_with_gmail, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.mark_opened(message_id=sent_message.id, user_id=user_with_gmail.id)

        assert result.status == "opened"
        assert result.opened_at is not None

    @pytest.mark.asyncio
    async def test_mark_replied(self, user_with_gmail, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.mark_replied(message_id=sent_message.id, user_id=user_with_gmail.id)

        assert result.status == "replied"
        assert result.replied_at is not None

    @pytest.mark.asyncio
    async def test_mark_bounced(self, user_with_gmail, sent_message):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.mark_bounced(
            message_id=sent_message.id,
            user_id=user_with_gmail.id,
            bounce_type="hard",
            error_message="Mailbox does not exist",
        )

        assert result.status == "bounced"
        assert result.bounce_type == "hard"


class TestPollChannelInbox:
    """Tests for inbox polling via channel handler."""

    @pytest.mark.asyncio
    async def test_poll_empty_thread_lookup(self, user_with_gmail):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager._poll_channel_inbox(
            user_id=user_with_gmail.id,
            thread_lookup={},
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_poll_finds_response(self, user_with_gmail, contact_with_email, test_company):
        from melting.core.outreach.outreach_manager import outreach_manager

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting.core.outreach.channels.email_handler.user_manager") as mock_um, \
             patch("melting.core.outreach.channels.email_handler.gmail_client") as mock_gmail:

            mock_um.get_valid_gmail_credentials = AsyncMock(
                return_value=("token", "testuser@gmail.com")
            )
            mock_gmail.list_messages = AsyncMock(return_value=[
                {"id": "msg_abc", "threadId": "thread_123"},
            ])
            mock_gmail.get_message = AsyncMock(return_value={"payload": {}})
            mock_gmail.parse_message_headers = lambda msg: {
                "from": "bob@testcompany.com",
                "subject": "Re: Hello",
            }
            mock_gmail.parse_message_body = lambda msg: "Thanks for reaching out!"

            result = await outreach_manager._poll_channel_inbox(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 1
            assert result[0]["external_message_id"] == "msg_abc"
            assert result[0]["external_thread_id"] == "thread_123"
            assert result[0]["contact_id"] == contact_with_email.id
            assert result[0]["from_email"] == "bob@testcompany.com"

    @pytest.mark.asyncio
    async def test_poll_ignores_own_messages(self, user_with_gmail, contact_with_email, test_company):
        from melting.core.outreach.outreach_manager import outreach_manager

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting.core.outreach.channels.email_handler.user_manager") as mock_um, \
             patch("melting.core.outreach.channels.email_handler.gmail_client") as mock_gmail:

            mock_um.get_valid_gmail_credentials = AsyncMock(
                return_value=("token", "testuser@gmail.com")
            )
            mock_gmail.list_messages = AsyncMock(return_value=[
                {"id": "msg_abc", "threadId": "thread_123"},
            ])
            mock_gmail.get_message = AsyncMock(return_value={"payload": {}})
            mock_gmail.parse_message_headers = lambda msg: {
                "from": "testuser@gmail.com",
                "subject": "Hello",
            }
            mock_gmail.parse_message_body = lambda msg: "Sending you a message"

            result = await outreach_manager._poll_channel_inbox(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 0

    @pytest.mark.asyncio
    async def test_poll_ignores_untracked_threads(self, user_with_gmail, contact_with_email, test_company):
        from melting.core.outreach.outreach_manager import outreach_manager

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting.core.outreach.channels.email_handler.user_manager") as mock_um, \
             patch("melting.core.outreach.channels.email_handler.gmail_client") as mock_gmail:

            mock_um.get_valid_gmail_credentials = AsyncMock(
                return_value=("token", "testuser@gmail.com")
            )
            mock_gmail.list_messages = AsyncMock(return_value=[
                {"id": "msg_xyz", "threadId": "thread_other"},
            ])
            mock_gmail.get_message = AsyncMock(return_value={})
            mock_gmail.parse_message_headers = lambda msg: {
                "from": "other@example.com",
                "subject": "Unrelated",
            }
            mock_gmail.parse_message_body = lambda msg: ""

            result = await outreach_manager._poll_channel_inbox(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 0


class TestRecordInboundMessage:
    """Tests for recording inbound messages."""

    @pytest.mark.asyncio
    async def test_record_inbound_message(self, user_with_gmail, contact_with_email):
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager._record_inbound(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            external_message_id="msg_inbound_123",
            external_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks for reaching out!",
        )

        assert result is not None
        assert result.direction == "inbound"
        assert result.external_message_id == "msg_inbound_123"
        assert result.subject == "Re: Hello"

    @pytest.mark.asyncio
    async def test_record_inbound_message_deduplication(self, user_with_gmail, contact_with_email):
        from melting.core.outreach.outreach_manager import outreach_manager

        result1 = await outreach_manager._record_inbound(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            external_message_id="msg_duplicate_123",
            external_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks!",
        )
        assert result1 is not None

        result2 = await outreach_manager._record_inbound(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            external_message_id="msg_duplicate_123",
            external_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks!",
        )
        assert result2 is None
