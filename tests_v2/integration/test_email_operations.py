"""
Tests for email_operations - V2

Tests email sending, drafts, and message queries.
V2 Design: Stateless functions (not class), outreach_messages table.

Mocking Strategy:
- Real DB (outreach_messages_dao, users_dao use test database)
- Mock gmail_client (no real Gmail in tests)
"""
import pytest
from unittest.mock import AsyncMock, patch

from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao
from melting_v2.core.exceptions import ValidationException, ResourceNotFoundException


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture
def mock_gmail_client():
    """Mock Gmail client for email sending."""
    with patch("melting_v2.core.email_operations.gmail_client") as mock:
        mock.send_email = AsyncMock(return_value={
            "gmail_message_id": "msg_abc123",
            "gmail_thread_id": "thread_xyz789",
        })
        yield mock


@pytest.fixture
def mock_gmail_credentials():
    """Mock user_manager.get_valid_gmail_credentials to bypass Fernet decryption."""
    with patch("melting_v2.core.user_manager.user_manager") as mock:
        mock.get_valid_gmail_credentials = AsyncMock(
            return_value=("test_access_token", "testuser@gmail.com")
        )
        yield mock


# Fixtures: user_with_gmail, contact_with_email, contact_without_email,
#           existing_draft, sent_message are in conftest.py


# =============================================================================
# SEND EMAIL
# =============================================================================


class TestSendEmail:
    """Tests for email sending."""

    @pytest.mark.asyncio
    async def test_send_email_success(self, user_with_gmail, contact_with_email, mock_gmail_client, mock_gmail_credentials):
        """Send email via Gmail succeeds."""
        from melting_v2.core.email_operations import send_email

        result = await send_email(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Hello!",
            body="This is a test email.",
        )

        assert result["status"] == "sent"
        assert result["gmail_message_id"] == "msg_abc123"
        mock_gmail_client.send_email.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_creates_record(self, user_with_gmail, contact_with_email, mock_gmail_client, mock_gmail_credentials):
        """Sending creates outreach_messages record."""
        from melting_v2.core.email_operations import send_email

        result = await send_email(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Test",
            body="Body",
        )

        # Verify record exists
        message = await outreach_messages_dao.get_by_id(result["id"])
        assert message is not None
        assert message.status == "sent"
        assert message.gmail_message_id == "msg_abc123"

    @pytest.mark.asyncio
    async def test_send_email_no_gmail_connected(self, test_user, contact_with_email):
        """Send without Gmail raises ValidationException."""
        from melting_v2.core.email_operations import send_email

        with pytest.raises(ValidationException) as exc_info:
            await send_email(
                user_id=test_user.id,
                contact_id=contact_with_email.id,
                subject="Test",
                body="Body",
            )

        assert "gmail" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_send_email_contact_no_email(self, user_with_gmail, contact_without_email, mock_gmail_credentials):
        """Send to contact without email raises ValidationException."""
        from melting_v2.core.email_operations import send_email

        with pytest.raises(ValidationException) as exc_info:
            await send_email(
                user_id=user_with_gmail.id,
                contact_id=contact_without_email.id,
                subject="Test",
                body="Body",
            )

        assert "email" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_send_email_as_reply(self, user_with_gmail, contact_with_email, mock_gmail_client, mock_gmail_credentials):
        """Send as reply to thread passes thread_id to Gmail."""
        from melting_v2.core.email_operations import send_email

        await send_email(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Re: Previous",
            body="Reply body",
            gmail_thread_id="existing_thread_123",
        )

        # Verify thread_id was passed to gmail_client
        call_kwargs = mock_gmail_client.send_email.call_args.kwargs
        assert call_kwargs.get("thread_id") == "existing_thread_123"


# =============================================================================
# SAVE DRAFT
# =============================================================================


class TestSaveDraft:
    """Tests for draft management."""

    @pytest.mark.asyncio
    async def test_save_draft(self, user_with_gmail, contact_with_email):
        """Create new draft returns message with status='draft'."""
        from melting_v2.core.email_operations import save_draft

        result = await save_draft(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Draft Subject",
            body="Draft body",
        )

        assert result["status"] == "draft"
        assert result["subject"] == "Draft Subject"

    @pytest.mark.asyncio
    async def test_save_draft_updates_existing(self, user_with_gmail, contact_with_email, existing_draft):
        """Update existing draft (upsert behavior)."""
        from melting_v2.core.email_operations import update_draft

        result = await update_draft(
            user_id=user_with_gmail.id,
            message_id=existing_draft.id,
            subject="Updated Subject",
            body="Updated body",
        )

        assert result["subject"] == "Updated Subject"
        assert result["body"] == "Updated body"

    @pytest.mark.asyncio
    async def test_save_draft_no_gmail(self, test_user, contact_with_email):
        """Draft without Gmail connected raises ValidationException."""
        from melting_v2.core.email_operations import save_draft

        with pytest.raises(ValidationException) as exc_info:
            await save_draft(
                user_id=test_user.id,
                contact_id=contact_with_email.id,
                subject="Test",
                body="Body",
            )

        assert "gmail" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_send_draft(self, user_with_gmail, existing_draft, mock_gmail_client, mock_gmail_credentials):
        """Send existing draft updates status to sent."""
        from melting_v2.core.email_operations import send_email

        result = await send_email(
            user_id=user_with_gmail.id,
            draft_id=existing_draft.id,
        )

        assert result["status"] == "sent"
        assert result["sent_at"] is not None

    @pytest.mark.asyncio
    async def test_send_draft_not_found(self, user_with_gmail, mock_gmail_credentials):
        """Send non-existent draft raises ResourceNotFoundException."""
        from melting_v2.core.email_operations import send_email

        with pytest.raises(ResourceNotFoundException):
            await send_email(
                user_id=user_with_gmail.id,
                draft_id="00000000-0000-0000-0000-000000000000",
            )


# =============================================================================
# GET MESSAGES
# =============================================================================


class TestGetMessages:
    """Tests for message retrieval."""

    @pytest.mark.asyncio
    async def test_get_message(self, user_with_gmail, sent_message):
        """Get message by ID."""
        from melting_v2.core.email_operations import get_message

        result = await get_message(
            user_id=user_with_gmail.id,
            message_id=sent_message.id,
        )

        assert result is not None
        assert result["id"] == sent_message.id

    @pytest.mark.asyncio
    async def test_get_message_not_found(self, user_with_gmail):
        """Get non-existent message raises ResourceNotFoundException."""
        from melting_v2.core.email_operations import get_message

        with pytest.raises(ResourceNotFoundException):
            await get_message(
                user_id=user_with_gmail.id,
                message_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_get_conversation(self, user_with_gmail, contact_with_email, sent_message):
        """Get all messages with contact sorted by date."""
        from melting_v2.core.email_operations import get_conversation

        # Add another message to the conversation
        await outreach_messages_dao.create(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            subject="Follow up",
            body="Following up...",
            channel="email",
            direction="outbound",
            status="sent",
        )

        result = await get_conversation(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
        )

        assert len(result) >= 2
        # Verify sent_message is in the conversation
        message_ids = [msg["id"] for msg in result]
        assert sent_message.id in message_ids

    @pytest.mark.asyncio
    async def test_list_messages_filters(self, user_with_gmail, contact_with_email, sent_message, existing_draft):
        """List with status/direction filters."""
        from melting_v2.core.email_operations import list_messages

        # Filter by status
        result = await list_messages(
            user_id=user_with_gmail.id,
            status="draft",
        )

        assert all(m["status"] == "draft" for m in result)

    @pytest.mark.asyncio
    async def test_get_drafts_for_contact(self, user_with_gmail, contact_with_email, existing_draft):
        """Find drafts for a specific contact."""
        from melting_v2.core.email_operations import get_drafts_for_contact

        result = await get_drafts_for_contact(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
        )

        assert len(result) >= 1
        assert all(m["status"] == "draft" for m in result)


# =============================================================================
# MESSAGE STATUS UPDATES
# =============================================================================


class TestMessageStatus:
    """Tests for message status tracking."""

    @pytest.mark.asyncio
    async def test_mark_delivered(self, user_with_gmail, sent_message):
        """Mark message as delivered sets delivered_at."""
        from melting_v2.core.email_operations import mark_delivered

        result = await mark_delivered(message_id=sent_message.id)

        assert result["status"] == "delivered"
        assert result["delivered_at"] is not None

    @pytest.mark.asyncio
    async def test_mark_opened(self, user_with_gmail, sent_message):
        """Mark message as opened sets opened_at."""
        from melting_v2.core.email_operations import mark_opened

        result = await mark_opened(message_id=sent_message.id)

        assert result["status"] == "opened"
        assert result["opened_at"] is not None

    @pytest.mark.asyncio
    async def test_mark_replied(self, user_with_gmail, sent_message):
        """Mark message as replied sets replied_at and status."""
        from melting_v2.core.email_operations import mark_replied

        result = await mark_replied(message_id=sent_message.id)

        assert result["status"] == "replied"
        assert result["replied_at"] is not None

    @pytest.mark.asyncio
    async def test_mark_bounced(self, user_with_gmail, sent_message):
        """Mark message as bounced sets bounce_type and status."""
        from melting_v2.core.email_operations import mark_bounced

        result = await mark_bounced(
            message_id=sent_message.id,
            bounce_type="hard",
            error_message="Mailbox does not exist",
        )

        assert result["status"] == "bounced"
        assert result["bounce_type"] == "hard"


# =============================================================================
# INBOX SCANNING
# =============================================================================


@pytest.fixture
def mock_gmail_client_inbox():
    """Mock Gmail client for inbox scanning tests."""
    with patch("melting_v2.core.email_operations.gmail_client") as mock:
        mock.list_messages = AsyncMock(return_value=[])
        mock.get_message = AsyncMock(return_value={})
        mock.parse_message_headers = lambda msg: {}
        mock.parse_message_body = lambda msg: ""
        yield mock


@pytest.fixture
def mock_user_manager():
    """Mock user_manager for Gmail credentials."""
    with patch("melting_v2.core.email_operations.user_manager") as mock:
        mock.get_valid_gmail_credentials = AsyncMock(
            return_value=("test_access_token", "testuser@gmail.com")
        )
        yield mock


class TestScanInboxForResponses:
    """Tests for inbox scanning."""

    @pytest.mark.asyncio
    async def test_scan_empty_thread_lookup(self, user_with_gmail):
        """Empty thread lookup returns empty results."""
        from melting_v2.core.email_operations import scan_inbox_for_responses

        # Empty thread_lookup returns early without calling Gmail
        result = await scan_inbox_for_responses(
            user_id=user_with_gmail.id,
            thread_lookup={},
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_scan_finds_response(self, user_with_gmail, contact_with_email, test_company):
        """Scan finds response in tracked thread."""
        from melting_v2.core.email_operations import scan_inbox_for_responses

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting_v2.core.user_manager.user_manager") as mock_um, \
             patch("melting_v2.core.email_operations.gmail_client") as mock_gmail:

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

            result = await scan_inbox_for_responses(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 1
            assert result[0]["gmail_message_id"] == "msg_abc"
            assert result[0]["gmail_thread_id"] == "thread_123"
            assert result[0]["contact_id"] == contact_with_email.id
            assert result[0]["from_email"] == "bob@testcompany.com"

    @pytest.mark.asyncio
    async def test_scan_ignores_own_messages(self, user_with_gmail, contact_with_email, test_company):
        """Scan ignores messages from own email (not responses)."""
        from melting_v2.core.email_operations import scan_inbox_for_responses

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting_v2.core.user_manager.user_manager") as mock_um, \
             patch("melting_v2.core.email_operations.gmail_client") as mock_gmail:

            mock_um.get_valid_gmail_credentials = AsyncMock(
                return_value=("token", "testuser@gmail.com")
            )
            mock_gmail.list_messages = AsyncMock(return_value=[
                {"id": "msg_abc", "threadId": "thread_123"},
            ])
            mock_gmail.get_message = AsyncMock(return_value={"payload": {}})
            # Message is FROM the user, not a response
            mock_gmail.parse_message_headers = lambda msg: {
                "from": "testuser@gmail.com",
                "subject": "Hello",
            }
            mock_gmail.parse_message_body = lambda msg: "Sending you a message"

            result = await scan_inbox_for_responses(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 0

    @pytest.mark.asyncio
    async def test_scan_ignores_untracked_threads(self, user_with_gmail, contact_with_email, test_company):
        """Scan ignores messages in threads not in lookup."""
        from melting_v2.core.email_operations import scan_inbox_for_responses

        thread_lookup = {
            "thread_123": {
                "contact_id": contact_with_email.id,
                "company_id": test_company.id,
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Test Company",
            }
        }

        with patch("melting_v2.core.user_manager.user_manager") as mock_um, \
             patch("melting_v2.core.email_operations.gmail_client") as mock_gmail:

            mock_um.get_valid_gmail_credentials = AsyncMock(
                return_value=("token", "testuser@gmail.com")
            )
            # Message is in a different thread
            mock_gmail.list_messages = AsyncMock(return_value=[
                {"id": "msg_xyz", "threadId": "thread_other"},
            ])

            result = await scan_inbox_for_responses(
                user_id=user_with_gmail.id,
                thread_lookup=thread_lookup,
            )

            assert len(result) == 0


class TestRecordInboundMessage:
    """Tests for recording inbound messages."""

    @pytest.mark.asyncio
    async def test_record_inbound_message(self, user_with_gmail, contact_with_email):
        """Record new inbound message."""
        from melting_v2.core.email_operations import record_inbound_message

        result = await record_inbound_message(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            gmail_message_id="msg_inbound_123",
            gmail_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks for reaching out!",
        )

        assert result is not None
        assert result["direction"] == "inbound"
        assert result["gmail_message_id"] == "msg_inbound_123"
        assert result["subject"] == "Re: Hello"

    @pytest.mark.asyncio
    async def test_record_inbound_message_deduplication(self, user_with_gmail, contact_with_email):
        """Recording same message twice returns None (deduplication)."""
        from melting_v2.core.email_operations import record_inbound_message

        # First record
        result1 = await record_inbound_message(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            gmail_message_id="msg_duplicate_123",
            gmail_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks!",
        )
        assert result1 is not None

        # Second record of same message
        result2 = await record_inbound_message(
            user_id=user_with_gmail.id,
            contact_id=contact_with_email.id,
            gmail_message_id="msg_duplicate_123",
            gmail_thread_id="thread_abc",
            from_email="bob@testcompany.com",
            subject="Re: Hello",
            body="Thanks!",
        )
        assert result2 is None
