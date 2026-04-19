"""
Unit tests for OutreachManager Phase 5 refactor.

Tests channel-agnostic dispatch: _send_via_channel replaces _send_via_gmail,
_poll_channel_inbox replaces _scan_gmail_inbox, _handle_contact_response uses
SequenceManager + CRM instead of CRM.mark_responded.

Mocking Strategy:
- Mock all DAOs (no real DB)
- Mock channel_registry (no real Gmail)
- Mock sequence_manager, contact_tracking_manager
"""

import inspect
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.outreach.channels.protocol import Attachment, InboundMessage, SendResult as ChannelSendResult
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.outreach.outreach_manager import OutreachManager


def _make_draft(**overrides):
    defaults = dict(
        id="draft-1",
        user_id="user-1",
        contact_id="contact-1",
        channel="email",
        direction="outbound",
        subject="Test Subject",
        body="Test body",
        status="draft",
        external_thread_id=None,
        external_message_id=None,
        sequence_id=None,
        sequence_step=None,
        template_id=None,
        attachments=None,
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        sent_at=None,
        delivered_at=None,
        opened_at=None,
        replied_at=None,
        error_message=None,
        bounce_type=None,
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


def _make_sent_message(**overrides):
    defaults = dict(
        id="draft-1",
        user_id="user-1",
        contact_id="contact-1",
        channel="email",
        direction="outbound",
        subject="Test Subject",
        body="Test body",
        status="sent",
        external_thread_id="thread-ext-1",
        external_message_id="msg-ext-1",
        sequence_id=None,
        sequence_step=None,
        template_id=None,
        attachments=None,
        sent_at=datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        delivered_at=None,
        opened_at=None,
        replied_at=None,
        error_message=None,
        bounce_type=None,
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


def _make_contact(**overrides):
    defaults = dict(
        id="contact-1",
        email="bob@example.com",
        first_name="Bob",
        last_name="Jones",
        company_id="company-1",
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


class TestSendViaChannel:
    """Tests for channel-agnostic send dispatch."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.fixture
    def mock_deps(self):
        """Mock all dependencies for _send_via_channel."""
        with patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry:
            mock_handler = AsyncMock()
            mock_handler.send = AsyncMock(return_value=ChannelSendResult(
                external_message_id="ext-msg-1",
                external_thread_id="ext-thread-1",
            ))
            mock_registry.get.return_value = mock_handler

            mock_dao.get_by_id_and_user = AsyncMock(return_value=_make_draft())
            mock_dao.mark_queued = AsyncMock(return_value=_make_draft(status="queued"))
            mock_dao.update_content = AsyncMock()
            mock_dao.mark_sent = AsyncMock(return_value=_make_sent_message())
            mock_dao.revert_to_draft = AsyncMock()

            mock_companies.get_contact = AsyncMock(return_value=_make_contact())

            yield {
                "dao": mock_dao,
                "companies": mock_companies,
                "registry": mock_registry,
                "handler": mock_handler,
            }

    @pytest.mark.asyncio
    async def test_dispatches_to_channel_handler(self, manager, mock_deps):
        """_send_via_channel calls handler.send() from channel_registry."""
        await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

        mock_deps["registry"].get.assert_called_once_with("email")
        mock_deps["handler"].send.assert_called_once()
        call_kwargs = mock_deps["handler"].send.call_args.kwargs
        assert call_kwargs["user_id"] == "user-1"
        assert call_kwargs["to"] == "bob@example.com"
        assert call_kwargs["subject"] == "Test Subject"
        assert call_kwargs["body"] == "Test body"

    @pytest.mark.asyncio
    async def test_marks_sent_with_external_ids(self, manager, mock_deps):
        """After handler.send(), marks message as sent with external IDs."""
        await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

        mock_deps["dao"].mark_sent.assert_called_once_with(
            message_id="draft-1",
            user_id="user-1",
            external_message_id="ext-msg-1",
            external_thread_id="ext-thread-1",
        )

    @pytest.mark.asyncio
    async def test_passes_thread_id_to_handler(self, manager, mock_deps):
        """Thread ID passed through to handler.send()."""
        await manager._send_via_channel(
            user_id="user-1",
            draft_id="draft-1",
            external_thread_id="existing-thread",
        )

        call_kwargs = mock_deps["handler"].send.call_args.kwargs
        assert call_kwargs["thread_id"] == "existing-thread"

    @pytest.mark.asyncio
    async def test_with_resume_attachment(self, manager, mock_deps):
        """Resume attachment is converted to Attachment and passed to handler."""
        with patch("melting.core.outreach.outreach_manager._fetch_resume_for_attachment", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = {
                "filename": "resume.pdf",
                "data": b"fake-pdf-data",
                "content_type": "application/pdf",
            }

            await manager._send_via_channel(
                user_id="user-1",
                draft_id="draft-1",
                attach_resume=True,
            )

            call_kwargs = mock_deps["handler"].send.call_args.kwargs
            attachments = call_kwargs["attachments"]
            assert len(attachments) == 1
            assert isinstance(attachments[0], Attachment)
            assert attachments[0].filename == "resume.pdf"

    @pytest.mark.asyncio
    async def test_updates_content_on_override(self, manager, mock_deps):
        """Subject/body overrides update draft before sending."""
        await manager._send_via_channel(
            user_id="user-1",
            draft_id="draft-1",
            subject="New Subject",
            body="New body",
        )

        mock_deps["dao"].update_content.assert_called_once()
        call_kwargs = mock_deps["dao"].update_content.call_args.kwargs
        assert call_kwargs["subject"] == "New Subject"
        assert call_kwargs["body"] == "New body"

    @pytest.mark.asyncio
    async def test_draft_not_found_raises(self, manager, mock_deps):
        """Non-existent or already-claimed draft raises ValidationException."""
        mock_deps["dao"].mark_queued = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="already being sent"):
            await manager._send_via_channel(user_id="user-1", draft_id="missing")

    @pytest.mark.asyncio
    async def test_contact_no_email_reverts_and_raises(self, manager, mock_deps):
        """Contact without email reverts draft to draft status and raises."""
        mock_deps["companies"].get_contact = AsyncMock(
            return_value=_make_contact(email=None)
        )

        with pytest.raises(ValidationException):
            await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

        mock_deps["dao"].revert_to_draft.assert_called_once_with("draft-1", "user-1")

    @pytest.mark.asyncio
    async def test_send_failure_reverts_to_draft(self, manager, mock_deps):
        """If handler.send() fails, draft reverts to draft status."""
        mock_deps["handler"].send = AsyncMock(side_effect=Exception("SMTP error"))

        with pytest.raises(Exception, match="SMTP error"):
            await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

        mock_deps["dao"].revert_to_draft.assert_called_once_with("draft-1", "user-1")
        mock_deps["dao"].mark_sent.assert_not_called()

    @pytest.mark.asyncio
    async def test_concurrent_send_second_caller_rejected(self, manager, mock_deps):
        """Second concurrent send attempt is rejected by mark_queued returning None."""
        # First call claims successfully
        call_count = 0

        async def mark_queued_once(message_id, user_id):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_draft(status="queued")
            return None  # Second caller loses the race

        mock_deps["dao"].mark_queued = AsyncMock(side_effect=mark_queued_once)

        # First send succeeds
        await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

        # Second send is rejected
        with pytest.raises(ValidationException, match="already being sent"):
            await manager._send_via_channel(user_id="user-1", draft_id="draft-1")

    @pytest.mark.asyncio
    async def test_appends_links_to_body(self, manager, mock_deps):
        """Links are appended to body before sending."""
        links = [{"label": "Portfolio", "url": "https://example.com"}]

        await manager._send_via_channel(
            user_id="user-1",
            draft_id="draft-1",
            links=links,
        )

        call_kwargs = mock_deps["handler"].send.call_args.kwargs
        assert "Portfolio" in call_kwargs["body"]
        assert "https://example.com" in call_kwargs["body"]


class TestPollChannelInbox:
    """Tests for channel-agnostic inbox polling."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.fixture
    def mock_deps(self):
        with patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry:
            mock_handler = AsyncMock()
            mock_handler.poll_inbox = AsyncMock(return_value=[])
            mock_registry.get.return_value = mock_handler
            yield {
                "registry": mock_registry,
                "handler": mock_handler,
            }

    @pytest.mark.asyncio
    async def test_empty_thread_lookup_returns_empty(self, manager, mock_deps):
        """Empty thread lookup returns [] without calling handler."""
        result = await manager._poll_channel_inbox(user_id="user-1", thread_lookup={})

        assert result == []
        mock_deps["handler"].poll_inbox.assert_not_called()

    @pytest.mark.asyncio
    async def test_dispatches_to_handler(self, manager, mock_deps):
        """poll_inbox calls handler.poll_inbox with thread_ids."""
        thread_lookup = {
            "thread-1": {"contact_id": "c1", "company_id": "co1",
                         "first_name": "Bob", "last_name": "Jones", "company_name": "Acme"},
        }

        await manager._poll_channel_inbox(user_id="user-1", thread_lookup=thread_lookup)

        mock_deps["handler"].poll_inbox.assert_called_once_with("user-1", ["thread-1"])

    @pytest.mark.asyncio
    async def test_maps_inbound_to_contacts(self, manager, mock_deps):
        """InboundMessages are mapped to contact_ids via thread_lookup."""
        thread_lookup = {
            "thread-1": {"contact_id": "c1", "company_id": "co1",
                         "first_name": "Bob", "last_name": "Jones", "company_name": "Acme"},
        }

        mock_deps["handler"].poll_inbox = AsyncMock(return_value=[
            InboundMessage(
                external_message_id="msg-in-1",
                external_thread_id="thread-1",
                from_address="bob@acme.com",
                subject="Re: Hello",
                body="Thanks for reaching out!",
            ),
        ])

        result = await manager._poll_channel_inbox(user_id="user-1", thread_lookup=thread_lookup)

        assert len(result) == 1
        assert result[0]["contact_id"] == "c1"
        assert result[0]["external_message_id"] == "msg-in-1"
        assert result[0]["from_email"] == "bob@acme.com"

    @pytest.mark.asyncio
    async def test_deduplicates_per_contact(self, manager, mock_deps):
        """Multiple messages from same contact only produce one response."""
        thread_lookup = {
            "thread-1": {"contact_id": "c1", "company_id": "co1",
                         "first_name": "Bob", "last_name": "Jones", "company_name": "Acme"},
            "thread-2": {"contact_id": "c1", "company_id": "co1",
                         "first_name": "Bob", "last_name": "Jones", "company_name": "Acme"},
        }

        mock_deps["handler"].poll_inbox = AsyncMock(return_value=[
            InboundMessage(
                external_message_id="msg-1", external_thread_id="thread-1",
                from_address="bob@acme.com", subject="Re: Hello", body="Hi",
            ),
            InboundMessage(
                external_message_id="msg-2", external_thread_id="thread-2",
                from_address="bob@acme.com", subject="Re: Follow up", body="Thanks",
            ),
        ])

        result = await manager._poll_channel_inbox(user_id="user-1", thread_lookup=thread_lookup)

        assert len(result) == 1


class TestHandleContactResponse:
    """Tests for response handling with SequenceManager + CRM."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.fixture
    def mock_deps(self):
        with patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.sequence_manager") as mock_seq, \
             patch("melting.core.outreach.outreach_manager.event_bus") as mock_event_bus, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies:

            # Default: message not a duplicate
            mock_msg_dao.has_message_by_external_id = AsyncMock(return_value=False)
            mock_msg_dao.create_inbound = AsyncMock(return_value=_make_sent_message(
                id="inbound-1", direction="inbound"
            ))

            # Default: enrolled contact
            tracking_mock = MagicMock(
                is_enrolled=True,
                draft_message_id="draft-1",
                sequence_id="seq-1",
            )
            mock_ct_dao.get_tracked_contact = AsyncMock(return_value=tracking_mock)
            mock_ct_dao.update_response_timestamp = AsyncMock()
            mock_ct_dao.create_activity = AsyncMock()

            mock_seq.clear_enrollment = AsyncMock()
            mock_msg_dao.delete = AsyncMock()

            mock_companies.get_contact = AsyncMock(return_value=_make_contact())
            mock_event_bus.emit = AsyncMock()

            yield {
                "msg_dao": mock_msg_dao,
                "ct_dao": mock_ct_dao,
                "seq": mock_seq,
                "event_bus": mock_event_bus,
                "companies": mock_companies,
            }

    def _make_response(self, **overrides):
        defaults = {
            "external_message_id": "msg-in-1",
            "external_thread_id": "thread-1",
            "contact_id": "contact-1",
            "company_id": "company-1",
            "from_email": "bob@example.com",
            "subject": "Re: Hello",
            "body": "Thanks!",
        }
        defaults.update(overrides)
        return defaults

    def _make_thread_lookup(self):
        return {
            "thread-1": {
                "contact_id": "contact-1",
                "company_id": "company-1",
                "first_name": "Bob",
                "last_name": "Jones",
                "company_name": "Acme",
            }
        }

    @pytest.mark.asyncio
    async def test_records_inbound_message(self, manager, mock_deps):
        """Inbound message is recorded in DB."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["msg_dao"].create_inbound.assert_called_once()

    @pytest.mark.asyncio
    async def test_clears_enrollment_for_enrolled(self, manager, mock_deps):
        """Enrolled contact has enrollment cleared via SequenceManager."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["seq"].clear_enrollment.assert_called_once_with(
            "user-1", "contact-1", terminal_status="responded"
        )

    @pytest.mark.asyncio
    async def test_deletes_draft_before_clearing(self, manager, mock_deps):
        """Pending draft is deleted before clearing enrollment."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["msg_dao"].delete.assert_called_once_with("draft-1", "user-1")

    @pytest.mark.asyncio
    async def test_sets_temperature_via_crm(self, manager, mock_deps):
        """Temperature is set to warm via CRM.set_temperature."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

            mock_crm.set_temperature.assert_called_once_with(
                user_id="user-1",
                contact_id="contact-1",
                temperature="warm",
            )

    @pytest.mark.asyncio
    async def test_updates_response_timestamp(self, manager, mock_deps):
        """last_response_at is updated."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["ct_dao"].update_response_timestamp.assert_called_once_with("user-1", "contact-1")

    @pytest.mark.asyncio
    async def test_skips_duplicate_message(self, manager, mock_deps):
        """Duplicate message returns early without further processing."""
        mock_deps["msg_dao"].has_message_by_external_id = AsyncMock(return_value=True)

        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

            mock_deps["seq"].clear_enrollment.assert_not_called()
            mock_crm.set_temperature.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_enrolled_skips_clear(self, manager, mock_deps):
        """Non-enrolled contact skips clear_enrollment."""
        tracking_mock = MagicMock(is_enrolled=False, draft_message_id=None)
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=tracking_mock)

        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["seq"].clear_enrollment.assert_not_called()
        mock_crm.set_temperature.assert_called_once()

    @pytest.mark.asyncio
    async def test_creates_respond_task(self, manager, mock_deps):
        """Emits ContactResponded event for respond task creation."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_manager") as mock_crm:
            mock_crm.set_temperature = AsyncMock()

            await manager._handle_contact_response(
                "user-1", self._make_response(), self._make_thread_lookup()
            )

        mock_deps["event_bus"].emit.assert_called()
        from melting.core.events import ContactResponded
        emitted_events = [call.args[0] for call in mock_deps["event_bus"].emit.call_args_list]
        respond_events = [e for e in emitted_events if isinstance(e, ContactResponded)]
        assert len(respond_events) == 1
        assert respond_events[0].user_id == "user-1"
        assert respond_events[0].contact_id == "contact-1"


class TestEnrollmentCleanup:
    """Tests that orphan drafts are cleaned up when enrollment/advance fails."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.mark.asyncio
    async def test_enroll_cleans_up_draft_on_failure(self, manager):
        """If enroll_contact fails after draft creation, the draft is deleted."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry, \
             patch("melting.core.outreach.outreach_manager.template_manager") as mock_tmpl:

            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_registry.get.return_value = mock_handler

            mock_ct_dao.get_tracked_contact = AsyncMock(return_value=MagicMock(
                sequence_id=None, enrollment_status=None,
            ))
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())

            mock_tmpl.render_template = AsyncMock(return_value={"subject": "Hi", "body": "Hello"})
            mock_msg_dao.create = AsyncMock(return_value=_make_draft(id="orphan-draft"))
            mock_msg_dao.delete = AsyncMock(return_value=True)

            # Sequence with a step
            seq_mock = MagicMock(steps=[{"template_id": "tmpl-1"}])
            with patch.object(manager, "get_sequence_by_id", return_value=seq_mock):
                # Enrollment fails
                mock_ct_dao.enroll_contact = AsyncMock(
                    side_effect=Exception("DB connection lost")
                )

                with pytest.raises(Exception, match="DB connection lost"):
                    await manager.enroll_contact(
                        user_id="user-1", contact_id="contact-1", sequence_id="seq-1",
                    )

                # Draft should be cleaned up
                mock_msg_dao.delete.assert_called_once_with("orphan-draft", "user-1")

    @pytest.mark.asyncio
    async def test_advance_cleans_up_draft_on_failure(self, manager):
        """If advance_step fails after draft creation, the draft is deleted."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry, \
             patch("melting.core.outreach.outreach_manager.template_manager") as mock_tmpl:

            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_registry.get.return_value = mock_handler

            tracking_mock = MagicMock(sequence_id="seq-1")
            mock_ct_dao.get_tracked_contact = AsyncMock(return_value=tracking_mock)
            mock_msg_dao.get_contact_threads = AsyncMock(return_value=[])
            mock_msg_dao.create = AsyncMock(return_value=_make_draft(id="orphan-draft"))
            mock_msg_dao.delete = AsyncMock(return_value=True)

            seq_mock = MagicMock(steps=[
                {"template_id": "tmpl-1"},
                {"template_id": "tmpl-2"},
            ])
            with patch.object(manager, "get_sequence_by_id", return_value=seq_mock):
                mock_tmpl.render_template = AsyncMock(return_value={"subject": "Follow up", "body": "Hi again"})

                # advance_step fails
                mock_ct_dao.advance_step = AsyncMock(
                    side_effect=Exception("DB timeout")
                )

                with pytest.raises(Exception, match="DB timeout"):
                    await manager.advance_step(
                        user_id="user-1", contact_id="contact-1", next_step=2,
                    )

                # Draft should be cleaned up
                mock_msg_dao.delete.assert_called_once_with("orphan-draft", "user-1")


class TestCreateDraftAuth:
    """Tests that draft creation uses channel auth check."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.mark.asyncio
    async def test_checks_channel_auth(self, manager):
        """Draft creation checks auth via channel_registry, not users_dao directly."""
        with patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_dao:

            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_registry.get.return_value = mock_handler

            mock_dao.create = AsyncMock(return_value=_make_draft())

            await manager._create_draft_record(
                user_id="user-1",
                contact_id="contact-1",
                subject="Test",
                body="Body",
            )

            mock_registry.get.assert_called_once_with("email")
            mock_handler.check_auth.assert_called_once_with("user-1")


class TestNoGmailReferences:
    """Verify OutreachManager has no gmail-specific imports or references."""

    def test_no_gmail_client_import(self):
        """OutreachManager module does not import gmail_client."""
        source = inspect.getsource(OutreachManager)
        assert "gmail_client" not in source

    def test_no_gmail_in_method_names(self):
        """No method names contain 'gmail'."""
        methods = [name for name in dir(OutreachManager) if not name.startswith("__")]
        gmail_methods = [m for m in methods if "gmail" in m.lower()]
        assert gmail_methods == [], f"gmail methods found: {gmail_methods}"

    def test_no_user_manager_lazy_import(self):
        """No lazy import of user_manager in OutreachManager methods."""
        source = inspect.getsource(OutreachManager)
        assert "from melting.core.user_manager import user_manager" not in source


def _make_tracking(**overrides):
    defaults = dict(
        user_id="user-1",
        contact_id="contact-1",
        sequence_id=None,
        enrollment_status=None,
        times_contacted=0,
        draft_message_id=None,
        current_step=0,
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


class TestOutreachGate:
    """Tests for _check_outreach_allowed gate in send_message and save_draft."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.fixture
    def mock_send_deps(self):
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.users_dao") as mock_users_dao:
            mock_users_dao.get_gmail_credentials = AsyncMock(return_value={"token": "tok"})
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())
            mock_companies.get_by_id = AsyncMock(return_value=MagicMock(name="Acme Corp"))
            mock_msg_dao.get_contact_threads = AsyncMock(return_value=[])
            yield {
                "ct_dao": mock_ct_dao,
                "msg_dao": mock_msg_dao,
                "companies": mock_companies,
                "users_dao": mock_users_dao,
            }

    @pytest.fixture
    def mock_draft_deps(self):
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.event_bus") as mock_event_bus:
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())
            mock_companies.get_by_id = AsyncMock(return_value=MagicMock(name="Acme Corp"))
            mock_msg_dao.get_contact_threads = AsyncMock(return_value=[])
            mock_event_bus.emit = AsyncMock()
            yield {
                "ct_dao": mock_ct_dao,
                "msg_dao": mock_msg_dao,
                "companies": mock_companies,
            }

    @pytest.mark.asyncio
    async def test_send_rejects_no_history_no_enrollment(self, manager, mock_send_deps):
        """send_message raises ValidationException when no enrollment, no threads, no external_thread_id."""
        mock_send_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_send_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])

        with pytest.raises(ValidationException, match="First-contact outreach requires a sequence"):
            await manager.send_message(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )

    @pytest.mark.asyncio
    async def test_send_error_includes_contact_and_company(self, manager, mock_send_deps):
        """Error message includes contact name and company name."""
        mock_send_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_send_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])

        with pytest.raises(ValidationException, match="Bob Jones"):
            await manager.send_message(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )

    @pytest.mark.asyncio
    async def test_gate_allows_external_thread_id(self, manager):
        """Gate allows when external_thread_id provided, even with no enrollment/history."""
        with patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao:
            mock_msg_dao.get_contact_threads = AsyncMock(return_value=[])
            tracking = _make_tracking(sequence_id=None, enrollment_status=None)
            # Should NOT raise
            await manager._check_outreach_allowed(
                user_id="user-1", contact_id="contact-1", tracking=tracking,
                external_thread_id="existing-thread", action="sending",
            )
            mock_msg_dao.get_contact_threads.assert_not_called()

    @pytest.mark.asyncio
    async def test_gate_allows_enrolled_contact(self, manager):
        """Gate allows when contact is enrolled in an active sequence."""
        with patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao:
            mock_msg_dao.get_contact_threads = AsyncMock(return_value=[])
            tracking = _make_tracking(sequence_id="seq-1", enrollment_status="awaiting_response")
            # Should NOT raise
            await manager._check_outreach_allowed(
                user_id="user-1", contact_id="contact-1", tracking=tracking,
                external_thread_id=None, action="sending",
            )
            mock_msg_dao.get_contact_threads.assert_not_called()

    @pytest.mark.asyncio
    async def test_gate_allows_prior_threads(self, manager):
        """Gate allows when contact has prior sent threads."""
        with patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao:
            mock_msg_dao.get_contact_threads = AsyncMock(
                return_value=[{"external_thread_id": "thread-old"}]
            )
            tracking = _make_tracking(sequence_id=None, enrollment_status=None)
            # Should NOT raise
            await manager._check_outreach_allowed(
                user_id="user-1", contact_id="contact-1", tracking=tracking,
                external_thread_id=None, action="sending",
            )

    @pytest.mark.asyncio
    async def test_send_unenrolled_status_rejected(self, manager, mock_send_deps):
        """sequence_id set but enrollment_status=unenrolled is treated as no enrollment."""
        mock_send_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id="seq-1", enrollment_status="unenrolled")
        )
        mock_send_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])

        with pytest.raises(ValidationException, match="First-contact outreach requires a sequence"):
            await manager.send_message(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )

    @pytest.mark.asyncio
    async def test_draft_rejects_no_history_no_enrollment(self, manager, mock_draft_deps):
        """save_draft raises ValidationException when no enrollment, no threads, no external_thread_id."""
        mock_draft_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_draft_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])

        with pytest.raises(ValidationException, match="First-contact outreach requires a sequence"):
            await manager.save_draft(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )

    @pytest.mark.asyncio
    async def test_draft_allows_external_thread_id(self, manager, mock_draft_deps):
        """Gate allows save_draft when external_thread_id is provided."""
        mock_draft_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_draft_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])
        mock_draft_deps["msg_dao"].get_user_messages = AsyncMock(return_value=[])
        mock_draft_deps["msg_dao"].create = AsyncMock(return_value=_make_draft())
        mock_draft_deps["ct_dao"].create_activity = AsyncMock()
        with patch("melting.core.outreach.outreach_manager.channel_registry") as mock_reg:
            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_reg.get.return_value = mock_handler
            # Should NOT raise
            await manager.save_draft(
                user_id="user-1", contact_id="contact-1",
                subject="Re: Hi", body="Hello",
                external_thread_id="existing-thread",
            )

    @pytest.mark.asyncio
    async def test_draft_allows_enrolled_contact(self, manager, mock_draft_deps):
        """Gate allows save_draft when contact is enrolled."""
        mock_draft_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(
                sequence_id="seq-1",
                enrollment_status="draft_pending",
                draft_message_id="draft-1",
            )
        )
        mock_draft_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])
        mock_draft_deps["msg_dao"].update_content = AsyncMock(return_value=_make_draft())
        mock_draft_deps["ct_dao"].create_activity = AsyncMock()
        # Should NOT raise (sequence draft path)
        await manager.save_draft(
            user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
        )

    @pytest.mark.asyncio
    async def test_draft_allows_prior_threads(self, manager, mock_draft_deps):
        """Gate allows save_draft when contact has prior sent threads."""
        mock_draft_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_draft_deps["msg_dao"].get_contact_threads = AsyncMock(
            return_value=[{"external_thread_id": "thread-old"}]
        )
        mock_draft_deps["msg_dao"].get_user_messages = AsyncMock(return_value=[])
        mock_draft_deps["msg_dao"].create = AsyncMock(return_value=_make_draft())
        mock_draft_deps["ct_dao"].create_activity = AsyncMock()
        with patch("melting.core.outreach.outreach_manager.channel_registry") as mock_reg:
            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_reg.get.return_value = mock_handler
            # Should NOT raise
            await manager.save_draft(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )

    @pytest.mark.asyncio
    async def test_draft_error_says_drafting(self, manager, mock_draft_deps):
        """save_draft error message says 'drafting' not 'sending'."""
        mock_draft_deps["ct_dao"].get_tracked_contact = AsyncMock(
            return_value=_make_tracking(sequence_id=None, enrollment_status=None)
        )
        mock_draft_deps["msg_dao"].get_contact_threads = AsyncMock(return_value=[])

        with pytest.raises(ValidationException, match="drafting"):
            await manager.save_draft(
                user_id="user-1", contact_id="contact-1", subject="Hi", body="Hello"
            )


class TestReEnrollmentGuard:
    """Tests for re-enrollment guard in enroll_contact."""

    @pytest.fixture
    def manager(self):
        return OutreachManager()

    @pytest.mark.asyncio
    async def test_rejects_reenrollment_after_outreach_sent(self, manager):
        """enroll_contact raises ValidationException when contact already received outreach."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies:
            mock_ct_dao.get_tracked_contact = AsyncMock(
                return_value=_make_tracking(sequence_id="old-seq", times_contacted=1)
            )
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())

            with pytest.raises(ValidationException, match="already received outreach"):
                await manager.enroll_contact(
                    user_id="user-1", contact_id="contact-1", sequence_id="new-seq"
                )

    @pytest.mark.asyncio
    async def test_rejection_error_includes_contact_name(self, manager):
        """Re-enrollment error includes contact name."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies:
            mock_ct_dao.get_tracked_contact = AsyncMock(
                return_value=_make_tracking(sequence_id="old-seq", times_contacted=2)
            )
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())

            with pytest.raises(ValidationException, match="Bob Jones"):
                await manager.enroll_contact(
                    user_id="user-1", contact_id="contact-1", sequence_id="new-seq"
                )

    @pytest.mark.asyncio
    async def test_auto_unenrolls_before_reenroll_when_no_outreach_sent(self, manager):
        """enroll_contact auto-unenrolls when enrolled but times_contacted == 0."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.template_manager") as mock_tmpl, \
             patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry, \
             patch("melting.core.outreach.outreach_manager.sequence_manager") as mock_seq_mgr:
            mock_ct_dao.get_tracked_contact = AsyncMock(
                return_value=_make_tracking(sequence_id="old-seq", times_contacted=0)
            )
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())
            mock_seq_mgr.unenroll_contact = AsyncMock(
                return_value=_make_tracking(sequence_id=None, enrollment_status=None)
            )
            mock_tmpl.render_template = AsyncMock(return_value={"subject": "Hi", "body": "Hello"})
            mock_msg_dao.create = AsyncMock(return_value=_make_draft(id="new-draft"))
            mock_ct_dao.enroll_contact = AsyncMock(
                return_value=_make_tracking(sequence_id="new-seq", enrollment_status="draft_pending")
            )

            seq_mock = MagicMock(steps=[{"template_id": "tmpl-1"}])
            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_registry.get.return_value = mock_handler

            with patch.object(manager, "get_sequence_by_id", return_value=seq_mock):
                await manager.enroll_contact(
                    user_id="user-1", contact_id="contact-1", sequence_id="new-seq"
                )

            mock_seq_mgr.unenroll_contact.assert_called_once_with("user-1", "contact-1")
            mock_ct_dao.enroll_contact.assert_called_once()

    @pytest.mark.asyncio
    async def test_fresh_enrollment_no_prior_sequence(self, manager):
        """Fresh enrollment (no prior sequence_id) proceeds without unenroll."""
        with patch("melting.core.outreach.outreach_manager.contact_tracking_dao") as mock_ct_dao, \
             patch("melting.core.outreach.outreach_manager.companies_dao") as mock_companies, \
             patch("melting.core.outreach.outreach_manager.outreach_messages_dao") as mock_msg_dao, \
             patch("melting.core.outreach.outreach_manager.template_manager") as mock_tmpl, \
             patch("melting.core.outreach.outreach_manager.channel_registry") as mock_registry, \
             patch("melting.core.outreach.outreach_manager.sequence_manager") as mock_seq_mgr:
            mock_ct_dao.get_tracked_contact = AsyncMock(
                return_value=_make_tracking(sequence_id=None, times_contacted=0)
            )
            mock_companies.get_contact = AsyncMock(return_value=_make_contact())
            mock_tmpl.render_template = AsyncMock(return_value={"subject": "Hi", "body": "Hello"})
            mock_msg_dao.create = AsyncMock(return_value=_make_draft(id="new-draft"))
            mock_ct_dao.enroll_contact = AsyncMock(
                return_value=_make_tracking(sequence_id="seq-1", enrollment_status="draft_pending")
            )

            seq_mock = MagicMock(steps=[{"template_id": "tmpl-1"}])
            mock_handler = AsyncMock()
            mock_handler.check_auth = AsyncMock(return_value=True)
            mock_registry.get.return_value = mock_handler

            with patch.object(manager, "get_sequence_by_id", return_value=seq_mock):
                await manager.enroll_contact(
                    user_id="user-1", contact_id="contact-1", sequence_id="seq-1"
                )

            mock_seq_mgr.unenroll_contact.assert_not_called()
            mock_ct_dao.enroll_contact.assert_called_once()


