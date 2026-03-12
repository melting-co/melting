"""
Tests for ContactTrackingManager and outreach_manager.py - V2

Tests cover:
- Contact tracking (track, untrack, update tracking, get tracked) → CRM
- Relationship metadata (notes, tags, starred, how_we_met) → CRM
- Enrollment workflow (enroll, unenroll) → OutreachManager
- Sending flow (send_message replaces approve_draft) → OutreachManager
- Step advancement (advance to next step) → OutreachManager
- Activity logging → CRM
- Temperature updates → CRM
- Inbox monitoring → OutreachManager
- Unified outreach API (save_draft, send_message, inbox, conversations) → OutreachManager

Note: Sequence CRUD tests in test_sequence_manager.py, outreach tests in test_email_operations.py
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.exceptions import ResourceNotFoundException, ValidationException


# Helper to generate valid UUIDs for mocks
def mock_uuid():
    return str(uuid.uuid4())


class TestTrackContact:
    """Tests for tracking contacts."""

    @pytest.mark.asyncio
    async def test_track_contact_new(self, test_user, test_contact):
        """Track a new contact."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        result = await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Met at conference",
        )

        assert result.user_id == test_user.id
        assert result.contact_id == test_contact.id
        assert result.notes == "Met at conference"
        assert result.temperature == "cold"
        assert result.enrollment_status is None

    @pytest.mark.asyncio
    async def test_track_contact_idempotent(self, test_user, test_contact):
        """Track same contact twice returns existing record."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        result1 = await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result2 = await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result1.contact_id == result2.contact_id

    @pytest.mark.asyncio
    async def test_track_contact_not_found(self, test_user, clean_database):
        """Track non-existent contact raises ResourceNotFoundException."""
        import uuid

        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        with pytest.raises(ResourceNotFoundException):
            await contact_tracking_manager.track_contact(
                user_id=test_user.id,
                contact_id=str(uuid.uuid4()),
            )


class TestUntrackContact:
    """Tests for untracking contacts."""

    @pytest.mark.asyncio
    async def test_untrack_contact(self, test_user, test_contact):
        """Untrack a tracked contact."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.untrack_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_untrack_contact_not_tracked(self, test_user, test_contact):
        """Untrack contact that wasn't tracked returns False."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        result = await contact_tracking_manager.untrack_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_untrack_enrolled_contact_cleans_up_draft(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """Untrack enrolled contact deletes pending draft from outreach_messages."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates a draft in outreach_messages)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        enrolled = await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )
        draft_id = enrolled.draft_message_id
        assert draft_id is not None

        # Verify draft exists
        draft = await outreach_messages_dao.get_by_id(draft_id)
        assert draft is not None

        # Untrack the enrolled contact
        result = await contact_tracking_manager.untrack_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        assert result is True

        # Draft should be deleted from outreach_messages (not orphaned)
        orphaned_draft = await outreach_messages_dao.get_by_id(draft_id)
        assert orphaned_draft is None


class TestUpdateTracking:
    """Tests for updating contact tracking."""

    @pytest.mark.asyncio
    async def test_update_tracking_notes(self, test_user, test_contact):
        """Update tracking notes."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Updated notes",
        )

        assert result.notes == "Updated notes"

    @pytest.mark.asyncio
    async def test_update_tracking_tags(self, test_user, test_contact):
        """Update tracking tags."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            tags=["priority", "referral"],
        )

        assert result.tags == ["priority", "referral"]

    @pytest.mark.asyncio
    async def test_update_tracking_starred(self, test_user, test_contact):
        """Update tracking is_starred."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            is_starred=True,
        )

        assert result.is_starred is True

    @pytest.mark.asyncio
    async def test_update_tracking_not_tracked(self, test_user, test_contact):
        """Update tracking for untracked contact raises ResourceNotFoundException."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        with pytest.raises(ResourceNotFoundException):
            await contact_tracking_manager.update_tracking(
                user_id=test_user.id,
                contact_id=test_contact.id,
                notes="New notes",
            )


class TestGetTrackedContact:
    """Tests for getting tracked contact."""

    @pytest.mark.asyncio
    async def test_get_tracked_contact(self, test_user, test_contact):
        """Get tracked contact with details."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Test notes",
        )
        result = await contact_tracking_manager.get_tracked_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # get_tracked_contact returns "id" for the contact, not "contact_id"
        assert result.id == test_contact.id
        assert result.tracking.notes == "Test notes"

    @pytest.mark.asyncio
    async def test_get_tracked_contact_not_found(self, test_user, test_contact):
        """Get untracked contact raises ResourceNotFoundException."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        with pytest.raises(ResourceNotFoundException):
            await contact_tracking_manager.get_tracked_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


class TestGetTrackedContacts:
    """Tests for listing tracked contacts with TrackedContactsResponse."""

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_returns_response(self, test_user, test_contact):
        """get_tracked_contacts() returns TrackedContactsResponse with contacts, total_count, temperature_counts."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.get_tracked_contacts(
            user_id=test_user.id,
        )

        assert len(result.contacts) >= 1
        assert result.total_count >= 1
        assert "cold" in result.temperature_counts

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_by_company(self, test_user, test_contact, test_company):
        """Filter by company still works with new response type."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.get_tracked_contacts(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(result.contacts) >= 1

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_by_temperature(self, test_user, test_contact):
        """Filter by temperature still works."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_tracking_manager.get_tracked_contacts(
            user_id=test_user.id,
            temperature="cold",
        )

        assert len(result.contacts) >= 1


class TestEnrollContact:
    """Tests for enrolling contacts in sequences (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_enroll_contact(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Enroll contact in sequence creates draft."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # First track the contact (CRM)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Enroll (OutreachManager)
        result = await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        assert result.enrollment_status == "draft_pending"
        assert result.sequence_id == test_sequence_with_template.id
        assert result.current_step == 1
        assert result.draft_message_id is not None
        assert result.is_enrolled is True

    @pytest.mark.asyncio
    async def test_enroll_contact_not_tracked(self, test_user, test_contact, test_sequence_with_template):
        """Enroll untracked contact raises ResourceNotFoundException."""
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ResourceNotFoundException):
            await outreach_manager.enroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
                sequence_id=test_sequence_with_template.id,
            )

    @pytest.mark.asyncio
    async def test_enroll_contact_invalid_sequence(self, test_user, test_contact):
        """Enroll with invalid sequence raises ResourceNotFoundException."""
        import uuid

        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ResourceNotFoundException):
            await outreach_manager.enroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
                sequence_id=str(uuid.uuid4()),
            )


class TestUnenrollContact:
    """Tests for unenrolling contacts from sequences (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_unenroll_contact(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Unenroll contact from sequence."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track (CRM) and enroll (OutreachManager)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Unenroll (OutreachManager)
        result = await outreach_manager.unenroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Manual unenroll should use NULL (not 'exhausted' which means sequence ran out of steps)
        assert result.enrollment_status is None
        assert result.sequence_id is None
        assert result.is_enrolled is False
        assert result.temperature == "cold"  # Unchanged by unenroll

    @pytest.mark.asyncio
    async def test_unenroll_contact_not_enrolled(self, test_user, test_contact):
        """Unenroll non-enrolled contact raises ValidationException."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await outreach_manager.unenroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


class TestSendSequenceDraft:
    """Tests for sending sequence drafts (replaces TestApproveDraft)."""

    @pytest.mark.asyncio
    async def test_send_sequence_draft(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Send pending sequence draft via send_message."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates real draft)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Mock _send_via_channel to avoid actual Gmail sending
        mock_response = MagicMock()
        mock_response.id = mock_uuid()
        mock_response.status = "sent"
        mock_response.external_message_id = "gmail_123"
        mock_response.external_thread_id = "thread_123"
        mock_response.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_response

            result = await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

        assert result.message_type == "sequence"
        assert result.message_id is not None

        # Verify tracking state updated
        tracking = await contact_tracking_dao.get_tracked_contact(
            user_with_gmail.id, test_contact.id
        )
        assert tracking.enrollment_status == "awaiting_response"

    @pytest.mark.asyncio
    async def test_send_no_pending_draft(self, test_user, test_contact):
        """Send with no pending draft and no subject/body raises ValidationException."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await outreach_manager.send_message(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


class TestGetPendingDrafts:
    """Tests for getting pending drafts (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_get_pending_drafts(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Get all contacts with pending drafts."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates real draft)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        results = await outreach_manager.get_pending_drafts(
            user_id=user_with_gmail.id,
        )

        assert len(results) >= 1
        assert any(d.contact_id == test_contact.id for d in results)


class TestAdvanceStep:
    """Tests for advancing to next sequence step (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_advance_step(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Advance contact to next step in sequence."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track (CRM) and enroll (OutreachManager)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Mark as sent to simulate step 1 completion
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 2
        result = await outreach_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=2,
        )

        assert result.current_step == 2
        assert result.enrollment_status == "draft_pending"
        assert result.draft_message_id is not None

    @pytest.mark.asyncio
    async def test_advance_step_sequence_complete(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Advance past last step marks as exhausted."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (starts at step 1)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Simulate completion of steps 1, 2, 3 (the last step)
        # Mark step 1 as sent
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 2
        await outreach_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=2,
        )
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 3 (last step)
        await outreach_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=3,
        )
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Try to advance beyond sequence - should mark as exhausted
        result = await outreach_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=4,  # Beyond the 3 steps in test_sequence
        )

        # Enrollment is cleared (exhausted = sequence done, no response)
        assert result.enrollment_status is None
        assert result.sequence_id is None
        assert result.is_enrolled is False


class TestLogActivity:
    """Tests for logging contact activities."""

    @pytest.mark.asyncio
    async def test_log_activity(self, test_user, test_contact):
        """Log an activity for a contact."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_tracking_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Initial outreach email sent",
            notes="Sent introduction email",
        )

        assert result.activity_type == "email_sent"
        assert result.title == "Initial outreach email sent"
        assert result.notes == "Sent introduction email"

    @pytest.mark.asyncio
    async def test_log_activity_with_metadata(self, test_user, test_contact):
        """Log activity with metadata."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_tracking_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="meeting",
            title="Coffee chat",
            metadata={"location": "Zoom", "duration_minutes": 30},
        )

        assert result.metadata["location"] == "Zoom"


class TestGetActivities:
    """Tests for contact activity timeline with standardized method names."""

    @pytest.mark.asyncio
    async def test_get_timeline(self, test_user, test_contact):
        """get_timeline() returns activities for a contact."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_tracking_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="note",
            title="Added to priority list",
        )

        results = await contact_tracking_manager.get_timeline(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert len(results) >= 1
        assert any(a.activity_type == "note" for a in results)

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, test_user, test_contact):
        """get_recent_activities() returns cross-contact activities."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_tracking_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Sent email",
        )

        results = await contact_tracking_manager.get_recent_activities(
            user_id=test_user.id,
        )

        assert len(results) >= 1


class TestSetTemperature:
    """Tests for setting contact temperature."""

    @pytest.mark.asyncio
    async def test_set_temperature_warm(self, test_user, test_contact):
        """Set temperature to warm (contact engaged)."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_tracking_manager.set_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="warm",
        )

        assert result.temperature == "warm"

    @pytest.mark.asyncio
    async def test_set_temperature_invalid(self, test_user, test_contact):
        """Set invalid temperature raises ValidationException."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await contact_tracking_manager.set_temperature(
                user_id=test_user.id,
                contact_id=test_contact.id,
                temperature="lukewarm",  # Invalid
            )

    @pytest.mark.asyncio
    async def test_set_temperature_not_tracked(self, test_user, test_contact):
        """Set temperature for untracked contact raises ResourceNotFoundException."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        with pytest.raises(ResourceNotFoundException):
            await contact_tracking_manager.set_temperature(
                user_id=test_user.id,
                contact_id=test_contact.id,
                temperature="warm",
            )

    @pytest.mark.asyncio
    async def test_set_temperature_hot(self, test_user, test_contact):
        """Set temperature to hot (strong relationship)."""
        from melting.core.contact_tracking_manager import (
            contact_tracking_manager,
        )

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_tracking_manager.set_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="hot",
        )

        assert result.temperature == "hot"


class TestMarkResponded:
    """Tests for mark_responded cleanup behavior."""

    @pytest.mark.asyncio
    async def test_mark_responded_deletes_pending_draft(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """mark_responded deletes pending draft from outreach_messages (not just NULLs the FK)."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates a draft in outreach_messages)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        enrolled = await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )
        draft_id = enrolled.draft_message_id
        assert draft_id is not None

        # Verify draft exists in outreach_messages
        draft = await outreach_messages_dao.get_by_id(draft_id)
        assert draft is not None
        assert draft.status == "draft"

        # Mark as responded (simulating a reply detected)
        result = await contact_tracking_manager.mark_responded(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            temperature="warm",
        )

        assert result.enrollment_status == "responded"
        assert result.draft_message_id is None

        # The actual draft record in outreach_messages should be DELETED
        orphaned_draft = await outreach_messages_dao.get_by_id(draft_id)
        assert orphaned_draft is None


class TestProcessInboxResponses:
    """Tests for inbox monitoring and response processing (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_process_inbox_no_enrolled_contacts(self, user_with_gmail):
        """Process inbox with no enrolled contacts returns empty."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )

        assert result.responses_detected == 0
        assert result.contacts_processed == []

    @pytest.mark.asyncio
    async def test_process_inbox_with_response(
        self, test_contact, test_sequence_with_template, user_with_gmail, test_company, mock_channel_auth
    ):
        """Process inbox detects response and updates contact status."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track (CRM) and enroll (OutreachManager)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Send the sequence draft via mocked send
        mock_response = MagicMock()
        mock_response.id = mock_uuid()
        mock_response.status = "sent"
        mock_response.external_message_id = "gmail_sent_123"
        mock_response.external_thread_id = "thread_inbox_test"
        mock_response.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_response
            await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

        # Create a sent message record with thread_id (simulating what send does)
        await outreach_messages_dao.create(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Hello",
            body="Initial message",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="gmail_sent_456",
            external_thread_id="thread_inbox_test",
        )

        # Mock _poll_channel_inbox to return a response
        with patch.object(outreach_manager, '_poll_channel_inbox', new_callable=AsyncMock) as mock_scan:
            mock_scan.return_value = [
                {
                    "external_message_id": "msg_response_789",
                    "external_thread_id": "thread_inbox_test",
                    "contact_id": test_contact.id,
                    "company_id": test_company.id,
                    "from_email": "alice@testcompany.com",
                    "subject": "Re: Hello",
                    "body": "Thanks for reaching out!",
                }
            ]

            result = await outreach_manager.process_inbox_responses(
                user_id=user_with_gmail.id,
            )

        assert result.responses_detected == 1
        assert test_contact.id in result.contacts_processed

        # Verify contact temperature updated to warm and enrollment cleared
        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        assert tracking.temperature == "warm"
        assert tracking.is_enrolled is False

    @pytest.mark.asyncio
    async def test_process_inbox_no_sent_messages(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """Process inbox with enrolled contacts but no sent messages."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll contact (draft_pending, not sent yet)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Should return empty since no messages have been sent (no thread_ids)
        result = await outreach_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )

        assert result.responses_detected == 0

    @pytest.mark.asyncio
    async def test_response_changes_status_to_engaged(
        self, test_contact, test_sequence_with_template, user_with_gmail, test_company, mock_channel_auth
    ):
        """After response is processed, contact status changes to engaged (unenrolled)."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll contact
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Send the sequence draft
        mock_response = MagicMock()
        mock_response.id = mock_uuid()
        mock_response.status = "sent"
        mock_response.external_message_id = "gmail_dup_123"
        mock_response.external_thread_id = "thread_dup_test"
        mock_response.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_response
            await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

        # Create sent message record
        await outreach_messages_dao.create(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Hello",
            body="Initial message",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="gmail_dup_456",
            external_thread_id="thread_dup_test",
        )

        response_data = {
            "external_message_id": "msg_dup_response",
            "external_thread_id": "thread_dup_test",
            "contact_id": test_contact.id,
            "company_id": test_company.id,
            "from_email": "alice@testcompany.com",
            "subject": "Re: Hello",
            "body": "First response!",
        }

        # Process response
        with patch.object(outreach_manager, '_poll_channel_inbox', new_callable=AsyncMock) as mock_scan:
            mock_scan.return_value = [response_data]
            result = await outreach_manager.process_inbox_responses(
                user_id=user_with_gmail.id,
            )

        assert result.responses_detected == 1
        assert test_contact.id in result.contacts_processed

        # Verify contact is now "warm" (no longer enrolled, but has terminal status)
        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        assert tracking.temperature == "warm"
        assert tracking.is_enrolled is False
        assert tracking.enrollment_status == "responded"  # Terminal status preserved

        # Second scan finds no enrolled contacts (correct behavior)
        result2 = await outreach_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )
        assert result2.responses_detected == 0


class TestSaveMessageDraft:
    """Tests for save_draft (unified draft API on OutreachManager)."""

    @pytest.mark.asyncio
    async def test_creates_one_off_draft_when_not_enrolled(self, user_with_gmail, test_contact, mock_channel_auth):
        """Creates a one-off draft when contact is NOT enrolled in a sequence."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track contact (not enrolled)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        result = await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Hello there",
            body="This is a one-off draft",
        )

        assert result.draft_type == "one_off"
        assert result.draft_id is not None
        assert result.subject == "Hello there"
        assert result.contact_id == test_contact.id

    @pytest.mark.asyncio
    async def test_updates_sequence_draft_when_enrolled(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """Updates existing sequence draft when contact IS enrolled with pending step."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates draft_pending state)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Save draft - should update the sequence draft
        result = await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Updated subject",
            body="Updated body for sequence",
        )

        assert result.draft_type == "sequence"
        assert result.draft_id is not None
        assert result.subject == "Updated subject"

    @pytest.mark.asyncio
    async def test_returns_correct_contact_info(self, user_with_gmail, test_contact, mock_channel_auth):
        """Returns correct draft_id, draft_type, and contact info."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        result = await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Test",
            body="Test body",
        )

        assert result.draft_id is not None
        assert result.draft_type is not None
        assert result.contact_id is not None
        assert result.contact_name == f"{test_contact.first_name} {test_contact.last_name}".strip()


class TestSendMessage:
    """Tests for send_message (unified send API on OutreachManager)."""

    @pytest.mark.asyncio
    async def test_sends_new_email_when_no_draft(self, test_contact, user_with_gmail, mock_channel_auth):
        """Sends new email when no pending draft exists."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track contact (no draft)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Mock _send_via_channel
        mock_msg = MagicMock()
        mock_msg.id = mock_uuid()
        mock_msg.external_message_id = "gmail_new_123"
        mock_msg.external_thread_id = "thread_new_123"
        mock_msg.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_msg

            result = await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
                subject="Fresh email",
                body="This is a brand new email",
            )

        assert result.message_type == "one_off"
        assert result.message_id is not None
        assert result.sent_at is not None

    @pytest.mark.asyncio
    async def test_sends_pending_sequence_draft(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """Sends pending sequence draft (content from enrollment)."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates draft with content)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        # Mock _send_via_channel
        mock_msg = MagicMock()
        mock_msg.id = mock_uuid()
        mock_msg.status = "sent"
        mock_msg.external_message_id = "gmail_seq_123"
        mock_msg.external_thread_id = "thread_seq_123"
        mock_msg.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_msg

            result = await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

        assert result.message_type == "sequence"
        assert result.message_id is not None

    @pytest.mark.asyncio
    async def test_sends_pending_one_off_draft(self, test_contact, user_with_gmail, mock_channel_auth):
        """Sends pending one-off draft."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and create one-off draft
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Draft subject",
            body="Draft body content",
        )

        # Mock _send_via_channel
        mock_msg = MagicMock()
        mock_msg.id = mock_uuid()
        mock_msg.external_message_id = "gmail_oneoff_123"
        mock_msg.external_thread_id = "thread_oneoff_123"
        mock_msg.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_msg

            result = await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

        assert result.message_type == "one_off"
        assert result.message_id is not None

    @pytest.mark.asyncio
    async def test_overrides_draft_content_when_provided(self, test_contact, user_with_gmail, mock_channel_auth):
        """Overrides draft subject/body when new values provided."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and create one-off draft
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="Original subject",
            body="Original body",
        )

        # Mock _send_via_channel
        mock_msg = MagicMock()
        mock_msg.id = mock_uuid()
        mock_msg.external_message_id = "gmail_override_123"
        mock_msg.external_thread_id = "thread_override_123"
        mock_msg.sent_at = datetime.now(timezone.utc)

        with patch.object(outreach_manager, '_send_via_channel', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = mock_msg

            result = await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
                subject="Overridden subject",
                body="Overridden body",
            )

        assert result.message_id is not None

    @pytest.mark.asyncio
    async def test_fails_when_no_draft_and_no_content(self, test_contact, user_with_gmail, mock_channel_auth):
        """Fails gracefully when no draft exists AND no subject/body provided."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track contact (no draft)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Try to send without subject/body - should fail
        with pytest.raises(ValidationException, match="subject and body required"):
            await outreach_manager.send_message(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )


class TestGetOutreachInbox:
    """Tests for get_outreach_inbox (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_drafts_or_replies(self, test_user):
        """Returns empty lists when no drafts and no replies."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_outreach_inbox(test_user.id)

        assert "pending_drafts" in result
        assert "new_replies" in result
        assert "draft_count" in result
        assert "reply_count" in result

    @pytest.mark.asyncio
    async def test_returns_sequence_drafts(
        self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth
    ):
        """Returns pending sequence drafts."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates sequence draft)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        result = await outreach_manager.get_outreach_inbox(user_with_gmail.id)

        assert result["draft_count"] >= 1
        # Find our draft
        our_draft = next(
            (d for d in result["pending_drafts"] if d["contact_id"] == test_contact.id),
            None
        )
        assert our_draft is not None
        assert our_draft["draft_type"] == "sequence"

    @pytest.mark.asyncio
    async def test_returns_one_off_drafts(self, user_with_gmail, test_contact, mock_channel_auth):
        """Returns pending one-off drafts."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and create one-off draft
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await outreach_manager.save_draft(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            subject="One-off subject",
            body="One-off body",
        )

        result = await outreach_manager.get_outreach_inbox(user_with_gmail.id)

        assert result["draft_count"] >= 1
        # Find our draft
        our_draft = next(
            (d for d in result["pending_drafts"] if d["contact_id"] == test_contact.id),
            None
        )
        assert our_draft is not None
        assert our_draft["draft_type"] == "one_off"
        assert our_draft["subject"] == "One-off subject"

    @pytest.mark.asyncio
    async def test_returns_contacts_who_replied(self, test_user, test_contact, test_company):
        """Returns contacts who have replied (last_response_at > last_contacted_at)."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track contact
        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Simulate we contacted them
        await contact_tracking_dao.increment_times_contacted(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Simulate they responded
        await contact_tracking_dao.update_response_timestamp(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await outreach_manager.get_outreach_inbox(test_user.id)

        assert result["reply_count"] >= 1
        # Find our contact in replies
        our_reply = next(
            (r for r in result["new_replies"] if r["contact_id"] == test_contact.id),
            None
        )
        assert our_reply is not None
        assert our_reply["last_response_at"] is not None


class TestGetConversationWithThreads:
    """Tests for get_conversation (via OutreachManager)."""

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_messages(self, test_user, test_contact):
        """Returns empty threads when no messages exist."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track contact but no messages
        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await outreach_manager.get_conversation(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result["threads"] == []
        assert result["total_messages"] == 0

    @pytest.mark.asyncio
    async def test_groups_messages_by_thread(self, test_user, test_contact):
        """Groups messages by gmail_thread_id correctly."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create messages in the same thread
        thread_id = "thread_group_test"
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            subject="Thread subject",
            body="Message 1",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="msg_1",
            external_thread_id=thread_id,
        )
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            subject="Re: Thread subject",
            body="Message 2",
            channel="email",
            direction="inbound",
            status="sent",
            external_message_id="msg_2",
            external_thread_id=thread_id,
        )

        result = await outreach_manager.get_conversation(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Should have one thread with 2 messages
        thread_with_id = next(
            (t for t in result["threads"] if t["external_thread_id"] == thread_id),
            None
        )
        assert thread_with_id is not None
        assert len(thread_with_id["messages"]) == 2

    @pytest.mark.asyncio
    async def test_returns_thread_id_for_replies(self, test_user, test_contact):
        """Returns gmail_thread_id for replying purposes."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        thread_id = "thread_reply_test"
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            subject="Test",
            body="Test message",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="msg_reply",
            external_thread_id=thread_id,
        )

        result = await outreach_manager.get_conversation(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Verify thread has external_thread_id for replying
        thread = next(
            (t for t in result["threads"] if t["external_thread_id"] == thread_id),
            None
        )
        assert thread is not None
        assert thread["external_thread_id"] == thread_id

    @pytest.mark.asyncio
    async def test_orders_threads_by_last_activity(self, test_user, test_contact):
        """Orders threads by last activity (newest first)."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao
        from melting.core.outreach.outreach_manager import outreach_manager

        await contact_tracking_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create two threads
        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            subject="Old thread",
            body="Old message",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="msg_old",
            external_thread_id="thread_old",
        )

        # Wait a moment to ensure different timestamps
        import asyncio
        await asyncio.sleep(0.1)

        await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            subject="New thread",
            body="New message",
            channel="email",
            direction="outbound",
            status="sent",
            external_message_id="msg_new",
            external_thread_id="thread_new",
        )

        result = await outreach_manager.get_conversation(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Filter to just our threads
        our_threads = [t for t in result["threads"] if t["external_thread_id"] in ["thread_old", "thread_new"]]
        assert len(our_threads) == 2

        # Newest should be first
        assert our_threads[0]["external_thread_id"] == "thread_new"
        assert our_threads[1]["external_thread_id"] == "thread_old"
