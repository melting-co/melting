"""
Tests for contact_relationship_manager.py - V2

Tests cover:
- Contact tracking (track, untrack, update tracking, get tracked)
- Relationship metadata (notes, tags, starred, how_we_met)
- Sequence management (create, update, delete)
- Enrollment workflow (enroll, unenroll)
- Draft approval flow (approve draft → send)
- Step advancement (advance to next step)
- Activity logging
"""

import pytest
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch

from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException


# Helper to generate valid UUIDs for mocks
def mock_uuid():
    return str(uuid.uuid4())


# =============================================================================
# CONTACT TRACKING TESTS
# =============================================================================


class TestTrackContact:
    """Tests for tracking contacts."""

    @pytest.mark.asyncio
    async def test_track_contact_new(self, test_user, test_contact):
        """Track a new contact."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Met at conference",
        )

        assert result["user_id"] == test_user.id
        assert result["contact_id"] == test_contact.id
        assert result["notes"] == "Met at conference"
        assert result["temperature"] == "cold"
        assert result["enrollment_status"] is None

    @pytest.mark.asyncio
    async def test_track_contact_idempotent(self, test_user, test_contact):
        """Track same contact twice returns existing record."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result1 = await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result2 = await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result1["contact_id"] == result2["contact_id"]

    @pytest.mark.asyncio
    async def test_track_contact_not_found(self, test_user, clean_database):
        """Track non-existent contact raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.track_contact(
                user_id=test_user.id,
                contact_id=str(uuid.uuid4()),
            )


class TestUntrackContact:
    """Tests for untracking contacts."""

    @pytest.mark.asyncio
    async def test_untrack_contact(self, test_user, test_contact):
        """Untrack a tracked contact."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_relationship_manager.untrack_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_untrack_contact_not_tracked(self, test_user, test_contact):
        """Untrack contact that wasn't tracked returns False."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.untrack_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result is False


class TestUpdateTracking:
    """Tests for updating contact tracking."""

    @pytest.mark.asyncio
    async def test_update_tracking_notes(self, test_user, test_contact):
        """Update tracking notes."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_relationship_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Updated notes",
        )

        assert result["notes"] == "Updated notes"

    @pytest.mark.asyncio
    async def test_update_tracking_tags(self, test_user, test_contact):
        """Update tracking tags."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_relationship_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            tags=["priority", "referral"],
        )

        assert result["tags"] == ["priority", "referral"]

    @pytest.mark.asyncio
    async def test_update_tracking_starred(self, test_user, test_contact):
        """Update tracking is_starred."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        result = await contact_relationship_manager.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            is_starred=True,
        )

        assert result["is_starred"] is True

    @pytest.mark.asyncio
    async def test_update_tracking_not_tracked(self, test_user, test_contact):
        """Update tracking for untracked contact raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.update_tracking(
                user_id=test_user.id,
                contact_id=test_contact.id,
                notes="New notes",
            )


class TestGetTrackedContact:
    """Tests for getting tracked contact."""

    @pytest.mark.asyncio
    async def test_get_tracked_contact(self, test_user, test_contact):
        """Get tracked contact with details."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Test notes",
        )
        result = await contact_relationship_manager.get_tracked_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result["contact_id"] == test_contact.id
        assert result["notes"] == "Test notes"

    @pytest.mark.asyncio
    async def test_get_tracked_contact_not_found(self, test_user, test_contact):
        """Get untracked contact raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.get_tracked_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


class TestGetTrackedContacts:
    """Tests for listing tracked contacts."""

    @pytest.mark.asyncio
    async def test_get_tracked_contacts(self, test_user, test_contact):
        """Get all tracked contacts."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        results = await contact_relationship_manager.get_tracked_contacts(
            user_id=test_user.id,
        )

        assert len(results) >= 1
        assert any(c["contact_id"] == test_contact.id for c in results)

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_by_company(self, test_user, test_contact, test_company):
        """Get tracked contacts filtered by company."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        results = await contact_relationship_manager.get_tracked_contacts(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(results) >= 1
        assert all(c["company_id"] == test_company.id for c in results)

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_by_temperature(self, test_user, test_contact):
        """Get tracked contacts filtered by temperature."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        results = await contact_relationship_manager.get_tracked_contacts(
            user_id=test_user.id,
            temperature="cold",
        )

        assert len(results) >= 1
        assert all(c["temperature"] == "cold" for c in results)


# =============================================================================
# SEQUENCE MANAGEMENT TESTS
# =============================================================================


class TestCreateSequence:
    """Tests for creating sequences."""

    @pytest.mark.asyncio
    async def test_create_sequence(self, test_user, test_company):
        """Create a new outreach sequence."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.create_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
            name="Outreach Campaign",
            steps=[
                {"step_number": 1, "delay_days": 0, "description": "Initial outreach"},
                {"step_number": 2, "delay_days": 3, "description": "Follow-up"},
            ],
        )

        assert result["user_id"] == test_user.id
        assert result["company_id"] == test_company.id
        assert result["name"] == "Outreach Campaign"
        assert len(result["steps"]) == 2
        assert result["status"] == "draft"

    @pytest.mark.asyncio
    async def test_create_sequence_missing_name(self, test_user, test_company):
        """Create sequence without name raises ValidationException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ValidationException):
            await contact_relationship_manager.create_sequence(
                user_id=test_user.id,
                company_id=test_company.id,
                name="",
                steps=[{"step_number": 1}],
            )

    @pytest.mark.asyncio
    async def test_create_sequence_empty_steps(self, test_user, test_company):
        """Create sequence with empty steps raises ValidationException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ValidationException):
            await contact_relationship_manager.create_sequence(
                user_id=test_user.id,
                company_id=test_company.id,
                name="Test Sequence",
                steps=[],
            )


class TestGetSequence:
    """Tests for getting sequences."""

    @pytest.mark.asyncio
    async def test_get_sequence(self, test_sequence):
        """Get sequence by user and company."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.get_sequence(
            user_id=test_sequence.user_id,
            company_id=test_sequence.company_id,
        )

        assert result["id"] == test_sequence.id
        assert result["name"] == "Test Outreach Sequence"

    @pytest.mark.asyncio
    async def test_get_sequence_not_found(self, test_user, test_company):
        """Get non-existent sequence returns None."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.get_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result is None


class TestUpdateSequence:
    """Tests for updating sequences."""

    @pytest.mark.asyncio
    async def test_update_sequence_name(self, test_sequence):
        """Update sequence name."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            name="Updated Sequence Name",
        )

        assert result["name"] == "Updated Sequence Name"

    @pytest.mark.asyncio
    async def test_update_sequence_status(self, test_sequence):
        """Update sequence status to active."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            status="active",
        )

        assert result["status"] == "active"

    @pytest.mark.asyncio
    async def test_update_sequence_steps(self, test_sequence):
        """Update sequence steps."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        new_steps = [
            {"step_number": 1, "delay_days": 0, "description": "New step 1"},
            {"step_number": 2, "delay_days": 5, "description": "New step 2"},
        ]
        result = await contact_relationship_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            steps=new_steps,
        )

        assert len(result["steps"]) == 2
        assert result["steps"][0]["description"] == "New step 1"

    @pytest.mark.asyncio
    async def test_update_sequence_not_found(self, test_user):
        """Update non-existent sequence raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.update_sequence(
                sequence_id=str(uuid.uuid4()),
                user_id=test_user.id,
                name="New Name",
            )


class TestDeleteSequence:
    """Tests for deleting sequences."""

    @pytest.mark.asyncio
    async def test_delete_sequence(self, test_sequence):
        """Delete a sequence."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.delete_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
        )

        assert result is True

        # Verify deleted
        seq = await contact_relationship_manager.get_sequence(
            user_id=test_sequence.user_id,
            company_id=test_sequence.company_id,
        )
        assert seq is None

    @pytest.mark.asyncio
    async def test_delete_sequence_not_found(self, test_user):
        """Delete non-existent sequence returns False."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        import uuid

        result = await contact_relationship_manager.delete_sequence(
            sequence_id=str(uuid.uuid4()),
            user_id=test_user.id,
        )

        assert result is False


# =============================================================================
# ENROLLMENT WORKFLOW TESTS
# =============================================================================


class TestEnrollContact:
    """Tests for enrolling contacts in sequences."""

    @pytest.mark.asyncio
    async def test_enroll_contact(self, test_contact, test_sequence, user_with_gmail):
        """Enroll contact in sequence creates draft."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # First track the contact (user_with_gmail is test_user with Gmail connected)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Let save_draft create a real message (requires Gmail connection)
        result = await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello {{first_name}}",
            body="Initial outreach message",
        )

        assert result["enrollment_status"] == "draft_pending"
        assert result["sequence_id"] == test_sequence.id
        assert result["current_step"] == 1
        assert result["draft_message_id"] is not None
        assert result["is_enrolled"] is True

    @pytest.mark.asyncio
    async def test_enroll_contact_not_tracked(self, test_user, test_contact, test_sequence):
        """Enroll untracked contact raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.enroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
                sequence_id=test_sequence.id,
                subject="Hello",
                body="Message",
            )

    @pytest.mark.asyncio
    async def test_enroll_contact_invalid_sequence(self, test_user, test_contact):
        """Enroll with invalid sequence raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        import uuid

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.enroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
                sequence_id=str(uuid.uuid4()),
                subject="Hello",
                body="Message",
            )


class TestUnenrollContact:
    """Tests for unenrolling contacts from sequences."""

    @pytest.mark.asyncio
    async def test_unenroll_contact(self, test_contact, test_sequence, user_with_gmail):
        """Unenroll contact from sequence."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # Track and enroll
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Message",
        )

        # Now unenroll
        result = await contact_relationship_manager.unenroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        # Enrollment cleared but temperature unchanged
        assert result["enrollment_status"] is None
        assert result["sequence_id"] is None
        assert result["is_enrolled"] is False
        assert result["temperature"] == "cold"  # Unchanged by unenroll

    @pytest.mark.asyncio
    async def test_unenroll_contact_not_enrolled(self, test_user, test_contact):
        """Unenroll non-enrolled contact raises ValidationException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await contact_relationship_manager.unenroll_contact(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


# =============================================================================
# DRAFT APPROVAL TESTS
# =============================================================================


class TestApproveDraft:
    """Tests for approving drafts (send email)."""

    @pytest.mark.asyncio
    async def test_approve_draft_sends_email(self, test_contact, test_sequence, user_with_gmail):
        """Approve draft sends email and updates status."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # Track and enroll (creates real draft)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Message",
        )

        # Approve draft - mock send_email since we don't want to actually send
        with patch("melting_v2.core.contact_relationship_manager.send_email") as mock_send:
            mock_send.return_value = {
                "id": mock_uuid(),
                "status": "sent",
                "gmail_message_id": "gmail_123",
                "gmail_thread_id": "thread_123",
            }

            result = await contact_relationship_manager.approve_draft(
                user_id=user_with_gmail.id,
                contact_id=test_contact.id,
            )

            assert result["enrollment_status"] == "awaiting_response"
            assert result["times_contacted"] == 1  # Incremented on send
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_approve_draft_no_pending_draft(self, test_user, test_contact):
        """Approve draft with no pending draft raises ValidationException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await contact_relationship_manager.approve_draft(
                user_id=test_user.id,
                contact_id=test_contact.id,
            )


class TestGetPendingDrafts:
    """Tests for getting pending drafts."""

    @pytest.mark.asyncio
    async def test_get_pending_drafts(self, test_contact, test_sequence, user_with_gmail):
        """Get all contacts with pending drafts."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # Track and enroll (creates real draft)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Message",
        )

        results = await contact_relationship_manager.get_pending_drafts(
            user_id=user_with_gmail.id,
        )

        assert len(results) >= 1
        assert any(d["contact_id"] == test_contact.id for d in results)


# =============================================================================
# STEP ADVANCEMENT TESTS
# =============================================================================


class TestAdvanceStep:
    """Tests for advancing to next sequence step."""

    @pytest.mark.asyncio
    async def test_advance_step(self, test_contact, test_sequence, user_with_gmail):
        """Advance contact to next step in sequence."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

        # Track and enroll contact (creates real draft)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Test Subject",
            body="Initial message",
        )

        # Mark as sent to simulate step 1 completion
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 2 - let it create a real draft
        result = await contact_relationship_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=2,
            subject="Follow-up: {{first_name}}",
            body="Following up on my previous message",
        )

        assert result["current_step"] == 2
        assert result["enrollment_status"] == "draft_pending"
        assert result["draft_message_id"] is not None

    @pytest.mark.asyncio
    async def test_advance_step_sequence_complete(self, test_contact, test_sequence, user_with_gmail):
        """Advance past last step marks as exhausted."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

        # Track and enroll (starts at step 1)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Step 1",
            body="Initial message",
        )

        # Simulate completion of steps 1, 2, 3 (the last step)
        # Mark step 1 as sent
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 2
        await contact_relationship_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=2,
            subject="Step 2",
            body="Follow up",
        )
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Advance to step 3 (last step)
        await contact_relationship_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=3,
            subject="Step 3",
            body="Final follow up",
        )
        await contact_tracking_dao.mark_sent(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        # Try to advance beyond sequence - should mark as exhausted (enrollment cleared)
        result = await contact_relationship_manager.advance_step(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            next_step=4,  # Beyond the 3 steps in test_sequence
            subject="Extra follow-up",
            body="This should exhaust",
        )

        # Enrollment is cleared (exhausted = sequence done, no response)
        assert result["enrollment_status"] is None
        assert result["sequence_id"] is None
        assert result["is_enrolled"] is False


# =============================================================================
# ACTIVITY LOGGING TESTS
# =============================================================================


class TestLogActivity:
    """Tests for logging contact activities."""

    @pytest.mark.asyncio
    async def test_log_activity(self, test_user, test_contact):
        """Log an activity for a contact."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_relationship_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Initial outreach email sent",
            notes="Sent introduction email",
        )

        assert result["activity_type"] == "email_sent"
        assert result["title"] == "Initial outreach email sent"
        assert result["notes"] == "Sent introduction email"

    @pytest.mark.asyncio
    async def test_log_activity_with_metadata(self, test_user, test_contact):
        """Log activity with metadata."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_relationship_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="meeting",
            title="Coffee chat",
            metadata={"location": "Zoom", "duration_minutes": 30},
        )

        assert result["metadata"]["location"] == "Zoom"


class TestGetActivities:
    """Tests for getting contact activities."""

    @pytest.mark.asyncio
    async def test_get_activities(self, test_user, test_contact):
        """Get activities for a contact."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_relationship_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="note",
            title="Added to priority list",
        )

        results = await contact_relationship_manager.get_activities(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert len(results) >= 1
        assert any(a["activity_type"] == "note" for a in results)

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, test_user, test_contact):
        """Get recent activities across all contacts."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_relationship_manager.log_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Sent email",
        )

        results = await contact_relationship_manager.get_recent_activities(
            user_id=test_user.id,
        )

        assert len(results) >= 1


# =============================================================================
# TEMPERATURE UPDATE TESTS
# =============================================================================


class TestSetTemperature:
    """Tests for setting contact temperature."""

    @pytest.mark.asyncio
    async def test_set_temperature_warm(self, test_user, test_contact):
        """Set temperature to warm (contact engaged)."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_relationship_manager.set_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="warm",
        )

        assert result["temperature"] == "warm"

    @pytest.mark.asyncio
    async def test_set_temperature_invalid(self, test_user, test_contact):
        """Set invalid temperature raises ValidationException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        with pytest.raises(ValidationException):
            await contact_relationship_manager.set_temperature(
                user_id=test_user.id,
                contact_id=test_contact.id,
                temperature="lukewarm",  # Invalid
            )

    @pytest.mark.asyncio
    async def test_set_temperature_not_tracked(self, test_user, test_contact):
        """Set temperature for untracked contact raises ResourceNotFoundException."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        with pytest.raises(ResourceNotFoundException):
            await contact_relationship_manager.set_temperature(
                user_id=test_user.id,
                contact_id=test_contact.id,
                temperature="warm",
            )

    @pytest.mark.asyncio
    async def test_set_temperature_hot(self, test_user, test_contact):
        """Set temperature to hot (strong relationship)."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        await contact_relationship_manager.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_relationship_manager.set_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="hot",
        )

        assert result["temperature"] == "hot"


# =============================================================================
# ENROLLED CONTACTS TESTS
# =============================================================================


class TestGetEnrolledContacts:
    """Tests for getting enrolled contacts."""

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts(self, test_contact, test_sequence, user_with_gmail):
        """Get contacts enrolled in a sequence."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # Track and enroll (creates real draft)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Message",
        )

        results = await contact_relationship_manager.get_enrolled_contacts(
            sequence_id=test_sequence.id,
        )

        assert len(results) >= 1
        assert any(c["contact_id"] == test_contact.id for c in results)


# =============================================================================
# INBOX MONITORING TESTS
# =============================================================================


class TestProcessInboxResponses:
    """Tests for inbox monitoring and response processing."""

    @pytest.mark.asyncio
    async def test_process_inbox_no_enrolled_contacts(self, user_with_gmail):
        """Process inbox with no enrolled contacts returns empty."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        result = await contact_relationship_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )

        assert result["responses_detected"] == 0
        assert result["contacts_processed"] == []

    @pytest.mark.asyncio
    async def test_process_inbox_with_response(
        self, test_contact, test_sequence, user_with_gmail, test_company
    ):
        """Process inbox detects response and updates contact status."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao

        # Track and enroll contact
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Initial message",
        )

        # Approve draft to create a sent message with thread_id
        with patch("melting_v2.core.contact_relationship_manager.send_email") as mock_send:
            mock_send.return_value = {
                "id": mock_uuid(),
                "status": "sent",
                "gmail_message_id": "gmail_sent_123",
                "gmail_thread_id": "thread_inbox_test",
            }
            await contact_relationship_manager.approve_draft(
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
            gmail_message_id="gmail_sent_456",
            gmail_thread_id="thread_inbox_test",
        )

        # Mock scan_inbox_for_responses to return a response
        with patch(
            "melting_v2.core.contact_relationship_manager.scan_inbox_for_responses"
        ) as mock_scan:
            mock_scan.return_value = [
                {
                    "gmail_message_id": "msg_response_789",
                    "gmail_thread_id": "thread_inbox_test",
                    "contact_id": test_contact.id,
                    "company_id": test_company.id,
                    "from_email": "alice@testcompany.com",
                    "subject": "Re: Hello",
                    "body": "Thanks for reaching out!",
                }
            ]

            result = await contact_relationship_manager.process_inbox_responses(
                user_id=user_with_gmail.id,
            )

        assert result["responses_detected"] == 1
        assert test_contact.id in result["contacts_processed"]

        # Verify contact temperature updated to warm and enrollment cleared
        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        assert tracking.temperature == "warm"
        assert tracking.is_enrolled is False

    @pytest.mark.asyncio
    async def test_process_inbox_no_sent_messages(
        self, test_contact, test_sequence, user_with_gmail
    ):
        """Process inbox with enrolled contacts but no sent messages."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager

        # Track and enroll contact (draft_pending, not sent yet)
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Initial message",
        )

        # Should return empty since no messages have been sent (no thread_ids)
        result = await contact_relationship_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )

        assert result["responses_detected"] == 0

    @pytest.mark.asyncio
    async def test_response_changes_status_to_engaged(
        self, test_contact, test_sequence, user_with_gmail, test_company
    ):
        """After response is processed, contact status changes to engaged (unenrolled)."""
        from melting_v2.core.contact_relationship_manager import contact_relationship_manager
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao

        # Track and enroll contact
        await contact_relationship_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        await contact_relationship_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            subject="Hello",
            body="Initial message",
        )

        # Simulate sent message
        with patch("melting_v2.core.contact_relationship_manager.send_email") as mock_send:
            mock_send.return_value = {
                "id": mock_uuid(),
                "status": "sent",
                "gmail_message_id": "gmail_dup_123",
                "gmail_thread_id": "thread_dup_test",
            }
            await contact_relationship_manager.approve_draft(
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
            gmail_message_id="gmail_dup_456",
            gmail_thread_id="thread_dup_test",
        )

        response_data = {
            "gmail_message_id": "msg_dup_response",
            "gmail_thread_id": "thread_dup_test",
            "contact_id": test_contact.id,
            "company_id": test_company.id,
            "from_email": "alice@testcompany.com",
            "subject": "Re: Hello",
            "body": "First response!",
        }

        # Process response
        with patch(
            "melting_v2.core.contact_relationship_manager.scan_inbox_for_responses"
        ) as mock_scan:
            mock_scan.return_value = [response_data]
            result = await contact_relationship_manager.process_inbox_responses(
                user_id=user_with_gmail.id,
            )

        assert result["responses_detected"] == 1
        assert test_contact.id in result["contacts_processed"]

        # Verify contact is now "warm" (no longer enrolled)
        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )
        assert tracking.temperature == "warm"
        assert tracking.is_enrolled is False
        assert tracking.enrollment_status is None

        # Second scan finds no enrolled contacts (correct behavior)
        result2 = await contact_relationship_manager.process_inbox_responses(
            user_id=user_with_gmail.id,
        )
        assert result2["responses_detected"] == 0
