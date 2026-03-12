"""
Tests for OutreachMessagesDAO - V2 Schema

Tests multi-channel message CRUD and status tracking.
V2 Design: Renamed from email_messages, supports multiple channels.
"""
import pytest

from melting.core.dao.outreach_messages_dao import outreach_messages_dao


class TestMessageCreation:
    """Tests for creating outreach messages."""

    @pytest.mark.asyncio
    async def test_create_message(self, test_user, test_contact):
        """Create outbound draft message."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Hi {{first_name}}, I wanted to reach out...",
            subject="Quick question",
            channel="email",
            direction="outbound",
            status="draft",
        )

        assert message is not None
        assert message.user_id == test_user.id
        assert message.contact_id == test_contact.id
        assert message.body == "Hi {{first_name}}, I wanted to reach out..."
        assert message.status == "draft"
        assert message.direction == "outbound"
        assert message.channel == "email"

    @pytest.mark.asyncio
    async def test_create_message_with_sequence(
        self, test_user, test_contact, test_sequence, test_template
    ):
        """Create message linked to sequence and template."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Follow-up message body",
            subject="Following up",
            sequence_id=test_sequence.id,
            template_id=test_template.id,
            sequence_step=2,
        )

        assert message.sequence_id == test_sequence.id
        assert message.template_id == test_template.id
        assert message.sequence_step == 2

    @pytest.mark.asyncio
    async def test_create_message_with_attachments(self, test_user, test_contact):
        """Create message with attachments JSONB."""
        attachments = [
            {"filename": "resume.pdf", "size": 125000, "mime_type": "application/pdf"},
            {"filename": "portfolio.pdf", "size": 250000, "mime_type": "application/pdf"},
        ]

        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Please find my resume attached",
            attachments=attachments,
        )

        assert message.attachments is not None
        assert len(message.attachments) == 2
        assert message.attachments[0]["filename"] == "resume.pdf"

    @pytest.mark.asyncio
    async def test_create_inbound_message(self, test_user, test_contact):
        """Create inbound message (contact reply)."""
        message = await outreach_messages_dao.create_inbound(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Thanks for reaching out! I'd love to chat.",
            subject="Re: Quick question",
            external_message_id="gmail-msg-123",
            external_thread_id="gmail-thread-456",
        )

        assert message.direction == "inbound"
        assert message.status == "replied"
        assert message.external_message_id == "gmail-msg-123"


class TestMessageQueries:
    """Tests for querying messages."""

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_user, test_contact):
        """Fetch message by ID."""
        created = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Test message",
        )

        message = await outreach_messages_dao.get_by_id(created.id)

        assert message is not None
        assert message.id == created.id

    @pytest.mark.asyncio
    async def test_get_by_id_and_user(self, test_user, test_contact):
        """Fetch message with user ownership check."""
        created = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Test message",
        )

        # Correct user
        message = await outreach_messages_dao.get_by_id_and_user(
            message_id=created.id,
            user_id=test_user.id,
        )
        assert message is not None

        # Wrong user
        message = await outreach_messages_dao.get_by_id_and_user(
            message_id=created.id,
            user_id="00000000-0000-0000-0000-000000000000",
        )
        assert message is None

    @pytest.mark.asyncio
    async def test_get_by_external_message_id(self, test_user, test_contact):
        """Fetch message by Gmail ID for deduplication."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Test message",
            external_message_id="unique-gmail-id-123",
        )

        message = await outreach_messages_dao.get_by_external_message_id(
            external_message_id="unique-gmail-id-123",
            user_id=test_user.id,
        )

        assert message is not None
        assert message.external_message_id == "unique-gmail-id-123"

    @pytest.mark.asyncio
    async def test_get_conversation_with_contact(self, test_user, test_contact):
        """Get all messages exchanged with a contact."""
        # Create outbound
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Initial message",
            direction="outbound",
        )
        # Create inbound reply
        await outreach_messages_dao.create_inbound(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Reply",
        )

        messages = await outreach_messages_dao.get_conversation_with_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert len(messages) == 2

    @pytest.mark.asyncio
    async def test_get_user_messages_with_filters(self, test_user, test_contact):
        """Get messages with direction/status/channel filters."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft 1",
            status="draft",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sent 1",
            status="sent",
        )

        drafts = await outreach_messages_dao.get_user_messages(
            user_id=test_user.id,
            status="draft",
        )
        assert len(drafts) == 1

        sent = await outreach_messages_dao.get_user_messages(
            user_id=test_user.id,
            status="sent",
        )
        assert len(sent) == 1

    @pytest.mark.asyncio
    async def test_get_drafts_for_user(self, test_user, test_contact):
        """Get all draft messages."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft 1",
            status="draft",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft 2",
            status="draft",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sent",
            status="sent",
        )

        drafts = await outreach_messages_dao.get_drafts_for_user(
            user_id=test_user.id,
        )

        assert len(drafts) == 2

    @pytest.mark.asyncio
    async def test_has_message_by_external_id(self, test_user, test_contact):
        """Check for existing Gmail message (deduplication)."""
        # Before creation
        exists = await outreach_messages_dao.has_message_by_external_id(
            user_id=test_user.id,
            external_message_id="new-gmail-id",
        )
        assert exists is False

        # After creation
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Test",
            external_message_id="new-gmail-id",
        )

        exists = await outreach_messages_dao.has_message_by_external_id(
            user_id=test_user.id,
            external_message_id="new-gmail-id",
        )
        assert exists is True


class TestMessageUpdates:
    """Tests for updating messages."""

    @pytest.mark.asyncio
    async def test_update_content(self, test_user, test_contact):
        """Update draft message content."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Original body",
            subject="Original subject",
            status="draft",
        )

        updated = await outreach_messages_dao.update_content(
            message_id=message.id,
            user_id=test_user.id,
            subject="Updated subject",
            body="Updated body",
        )

        assert updated.subject == "Updated subject"
        assert updated.body == "Updated body"

    @pytest.mark.asyncio
    async def test_update_content_only_drafts(self, test_user, test_contact):
        """Content updates only work on drafts."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Original",
            status="sent",
        )

        updated = await outreach_messages_dao.update_content(
            message_id=message.id,
            user_id=test_user.id,
            body="New body",
        )

        # Should return None because message is not a draft
        assert updated is None

    @pytest.mark.asyncio
    async def test_mark_queued(self, test_user, test_contact):
        """Mark draft as queued for sending."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Ready to send",
            status="draft",
        )

        updated = await outreach_messages_dao.mark_queued(
            message_id=message.id,
            user_id=test_user.id,
        )

        assert updated.status == "queued"

    @pytest.mark.asyncio
    async def test_mark_sent(self, test_user, test_contact):
        """Mark message as sent with Gmail tracking info."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sending",
            status="queued",
        )

        updated = await outreach_messages_dao.mark_sent(
            message_id=message.id,
            user_id=test_user.id,
            external_message_id="gmail-sent-123",
            external_thread_id="gmail-thread-456",
        )

        assert updated.status == "sent"
        assert updated.sent_at is not None
        assert updated.external_message_id == "gmail-sent-123"

    @pytest.mark.asyncio
    async def test_mark_delivered(self, test_user, test_contact):
        """Mark message as delivered."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Delivered",
            status="sent",
        )

        updated = await outreach_messages_dao.mark_delivered(message.id, test_user.id)

        assert updated.status == "delivered"
        assert updated.delivered_at is not None

    @pytest.mark.asyncio
    async def test_mark_opened(self, test_user, test_contact):
        """Mark message as opened (tracking pixel)."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Opened",
            status="delivered",
        )

        updated = await outreach_messages_dao.mark_opened(message.id, test_user.id)

        assert updated.status == "opened"
        assert updated.opened_at is not None

    @pytest.mark.asyncio
    async def test_mark_replied(self, test_user, test_contact):
        """Mark message as replied (response detected)."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Got reply",
            status="sent",
        )

        updated = await outreach_messages_dao.mark_replied(message.id, test_user.id)

        assert updated.status == "replied"
        assert updated.replied_at is not None

    @pytest.mark.asyncio
    async def test_mark_bounced(self, test_user, test_contact):
        """Mark message as bounced with type."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Bounced",
            status="sent",
        )

        updated = await outreach_messages_dao.mark_bounced(
            message_id=message.id,
            user_id=test_user.id,
            bounce_type="hard",
            error_message="User not found",
        )

        assert updated.status == "bounced"
        assert updated.bounce_type == "hard"
        assert updated.error_message == "User not found"

    @pytest.mark.asyncio
    async def test_mark_failed(self, test_user, test_contact):
        """Mark message as failed (send error)."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Failed",
            status="queued",
        )

        updated = await outreach_messages_dao.mark_failed(
            message_id=message.id,
            user_id=test_user.id,
            error_message="SMTP connection refused",
        )

        assert updated.status == "failed"
        assert updated.error_message == "SMTP connection refused"


class TestMessageDeletion:
    """Tests for deleting messages."""

    @pytest.mark.asyncio
    async def test_delete_draft(self, test_user, test_contact):
        """Delete draft message."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="To delete",
            status="draft",
        )

        result = await outreach_messages_dao.delete(
            message_id=message.id,
            user_id=test_user.id,
        )

        assert result is True

        # Verify deleted
        deleted = await outreach_messages_dao.get_by_id(message.id)
        assert deleted is None

    @pytest.mark.asyncio
    async def test_delete_only_drafts(self, test_user, test_contact):
        """Only drafts can be deleted."""
        message = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sent message",
            status="sent",
        )

        result = await outreach_messages_dao.delete(
            message_id=message.id,
            user_id=test_user.id,
        )

        # Should return False because message is not a draft
        assert result is False


class TestMessageStats:
    """Tests for message statistics."""

    @pytest.mark.asyncio
    async def test_count_by_status(self, test_user, test_contact):
        """Get message counts grouped by status."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft 1",
            status="draft",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft 2",
            status="draft",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sent",
            status="sent",
        )

        counts = await outreach_messages_dao.count_by_status(
            user_id=test_user.id,
        )

        assert counts["draft"] == 2
        assert counts["sent"] == 1

    @pytest.mark.asyncio
    async def test_count_for_contact(self, test_user, test_contact):
        """Get message count for a specific contact."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Message 1",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Message 2",
        )

        count = await outreach_messages_dao.count_for_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert count == 2


class TestThreadQueries:
    """Tests for Gmail thread queries."""

    @pytest.mark.asyncio
    async def test_get_thread_messages(self, test_user, test_contact):
        """Get all messages in a Gmail thread."""
        # Create messages in same thread
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="First in thread",
            external_thread_id="thread-123",
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Second in thread",
            external_thread_id="thread-123",
        )
        # Different thread
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Different thread",
            external_thread_id="thread-456",
        )

        messages = await outreach_messages_dao.get_thread_messages(
            user_id=test_user.id,
            external_thread_id="thread-123",
        )

        assert len(messages) == 2

    @pytest.mark.asyncio
    async def test_get_threads_for_contact(self, test_user, test_contact):
        """Get distinct threads for a contact, replacing dropped gmail_thread_ids column."""
        # Create sent messages in two threads
        msg1 = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="First thread msg",
            external_thread_id="thread-abc",
            status="draft",
        )
        await outreach_messages_dao.mark_sent(
            msg1.id, test_user.id,
            external_message_id="ext-msg-1",
            external_thread_id="thread-abc",
        )

        msg2 = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Second thread msg",
            external_thread_id="thread-def",
            status="draft",
        )
        await outreach_messages_dao.mark_sent(
            msg2.id, test_user.id,
            external_message_id="ext-msg-2",
            external_thread_id="thread-def",
        )

        # Draft-only message (no thread ID) should be excluded
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Draft only",
        )

        threads = await outreach_messages_dao.get_threads_for_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert len(threads) == 2
        # Should include channel and external_thread_id
        assert threads[0]["external_thread_id"] in ["thread-abc", "thread-def"]
        assert threads[0]["channel"] == "email"
        # Should be sorted by most recent first
        thread_ids = [t["external_thread_id"] for t in threads]
        assert "thread-abc" in thread_ids
        assert "thread-def" in thread_ids

    @pytest.mark.asyncio
    async def test_get_threads_for_contact_empty(self, test_user, test_contact):
        """Returns empty list when no threads exist."""
        threads = await outreach_messages_dao.get_threads_for_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        assert threads == []

    @pytest.mark.asyncio
    async def test_get_messages_for_sequence(
        self, test_user, test_contact, test_sequence
    ):
        """Get all messages for a sequence."""
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sequence message 1",
            sequence_id=test_sequence.id,
            sequence_step=1,
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Sequence message 2",
            sequence_id=test_sequence.id,
            sequence_step=2,
        )

        messages = await outreach_messages_dao.get_messages_for_sequence(
            sequence_id=test_sequence.id,
            user_id=test_user.id,
        )

        assert len(messages) == 2
