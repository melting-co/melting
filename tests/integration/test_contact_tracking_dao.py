"""
Tests for ContactTrackingDAO - V2 Schema

Tests user contact tracking, sequences, enrollment, and activities.
V2 Redesign: Separate temperature (relationship) from enrollment_status (sequence state).
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.outreach_messages_dao import outreach_messages_dao


def make_uuid() -> str:
    """Generate a valid UUID string for test data."""
    return str(uuid.uuid4())


async def create_draft_message(user_id: str, contact_id: str) -> str:
    """Create a draft message and return its ID for FK constraints."""
    message = await outreach_messages_dao.create(
        user_id=user_id,
        contact_id=contact_id,
        body="Test draft message body",
        subject="Test subject",
        status="draft",
    )
    return message.id


class TestContactTrackingCRUD:
    """Tests for basic contact tracking CRUD operations."""

    @pytest.mark.asyncio
    async def test_track_contact(self, test_user, test_contact):
        """Add contact to user's tracking list."""
        tracking = await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Met at conference",
        )

        assert tracking is not None
        assert tracking.user_id == test_user.id
        assert tracking.contact_id == test_contact.id
        assert tracking.temperature == "cold"  # Default temperature
        assert tracking.notes == "Met at conference"
        assert tracking.is_enrolled is False  # Derived from sequence_id
        assert tracking.enrollment_status is None

    @pytest.mark.asyncio
    async def test_track_contact_upsert(self, test_user, test_contact):
        """Tracking same contact twice updates via upsert."""
        # First track
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Track again with notes
        tracking = await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Updated notes",
        )

        assert tracking.notes == "Updated notes"

    @pytest.mark.asyncio
    async def test_untrack_contact(self, test_user, test_contact):
        """Remove contact from user's tracking."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        result = await contact_tracking_dao.untrack_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert result is True

        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        assert tracking is None

    @pytest.mark.asyncio
    async def test_update_tracking(self, test_user, test_contact):
        """Update contact tracking relationship fields."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        tracking = await contact_tracking_dao.update_tracking(
            user_id=test_user.id,
            contact_id=test_contact.id,
            notes="Great connection",
            tags=["engineering", "hiring"],
            is_starred=True,
            how_we_met="LinkedIn",
            can_refer_me=True,
        )

        assert tracking.notes == "Great connection"
        assert "engineering" in tracking.tags
        assert tracking.is_starred is True
        assert tracking.how_we_met == "LinkedIn"
        assert tracking.can_refer_me is True

    @pytest.mark.asyncio
    async def test_update_temperature(self, test_user, test_contact):
        """Temperature update changes relationship warmth."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Set to warm
        tracking = await contact_tracking_dao.update_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="warm",
        )

        assert tracking.temperature == "warm"
        # Temperature is independent of enrollment
        assert tracking.is_enrolled is False


class TestContactTrackingQueries:
    """Tests for tracking query operations."""

    @pytest.mark.asyncio
    async def test_get_tracked_contact(self, test_user, test_contact):
        """Fetch single tracking record."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        tracking = await contact_tracking_dao.get_tracked_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert tracking is not None
        assert tracking.contact_id == test_contact.id

    @pytest.mark.asyncio
    async def test_get_tracked_contacts(self, test_user, test_company):
        """Get all tracked contacts with joined details."""
        from melting.core.dao.companies_dao import companies_dao

        # Create multiple contacts
        contact1 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "title": "Engineer",
            "source": "apollo",
        })
        contact2 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "title": "Manager",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact1.id
        )
        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact2.id
        )

        contacts = await contact_tracking_dao.get_tracked_contacts(
            user_id=test_user.id,
        )

        assert len(contacts) == 2
        # Verify contact details are joined
        names = [c["first_name"] for c in contacts]
        assert "Alice" in names
        assert "Bob" in names

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_with_filters(self, test_user, test_company):
        """Filter tracked contacts by status, is_enrolled, is_starred."""
        from melting.core.dao.companies_dao import companies_dao

        contact1 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "source": "apollo",
        })
        contact2 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact1.id
        )
        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact2.id
        )

        # Star one contact
        await contact_tracking_dao.update_tracking(
            user_id=test_user.id,
            contact_id=contact1.id,
            is_starred=True,
        )

        starred = await contact_tracking_dao.get_tracked_contacts(
            user_id=test_user.id,
            is_starred=True,
        )

        assert len(starred) == 1
        assert starred[0]["first_name"] == "Alice"

    @pytest.mark.asyncio
    async def test_get_pending_drafts(self, test_user, test_contact, test_sequence):
        """Get contacts with draft_pending status."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        # Enroll contact (sets status to draft_pending)
        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )

        drafts = await contact_tracking_dao.get_pending_drafts(
            user_id=test_user.id,
        )

        assert len(drafts) == 1
        # first_name is nested under "contact" in the response structure
        assert drafts[0]["contact"]["first_name"] == test_contact.first_name


class TestSequenceOperations:
    """Tests for outreach sequence CRUD."""

    @pytest.mark.asyncio
    async def test_create_sequence(self, test_user, test_company):
        """Create outreach sequence with steps JSONB."""
        steps = [
            {"step_number": 1, "delay_days": 0, "template_id": None},
            {"step_number": 2, "delay_days": 3, "template_id": None},
        ]

        sequence = await contact_tracking_dao.create_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
            name="Initial Outreach",
            steps=steps,
            status="draft",
        )

        assert sequence is not None
        assert sequence.name == "Initial Outreach"
        assert len(sequence.steps) == 2
        assert sequence.steps[0]["delay_days"] == 0

    @pytest.mark.asyncio
    async def test_get_sequence(self, test_user, test_company):
        """Fetch sequence by user+company (unique constraint)."""
        await contact_tracking_dao.create_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
            name="Test Sequence",
            steps=[{"step_number": 1}],
        )

        sequence = await contact_tracking_dao.get_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert sequence is not None
        assert sequence.name == "Test Sequence"

    @pytest.mark.asyncio
    async def test_get_sequence_by_id(self, test_sequence):
        """Fetch sequence by UUID."""
        sequence = await contact_tracking_dao.get_sequence_by_id(
            test_sequence.id, test_sequence.user_id
        )

        assert sequence is not None
        assert sequence.id == test_sequence.id

    @pytest.mark.asyncio
    async def test_update_sequence(self, test_sequence):
        """Update sequence status and steps."""
        updated = await contact_tracking_dao.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            status="active",
            name="Updated Name",
        )

        assert updated.status == "active"
        assert updated.name == "Updated Name"

    @pytest.mark.asyncio
    async def test_delete_sequence(self, test_sequence):
        """Delete sequence (contacts get sequence_id set to NULL)."""
        result = await contact_tracking_dao.delete_sequence(
            test_sequence.id, test_sequence.user_id
        )
        assert result is True

        sequence = await contact_tracking_dao.get_sequence_by_id(
            test_sequence.id, test_sequence.user_id
        )
        assert sequence is None


class TestEnrollmentOperations:
    """Tests for contact enrollment in sequences."""

    @pytest.mark.asyncio
    async def test_enroll_contact(self, test_user, test_contact, test_sequence):
        """Enroll contact sets enrollment_status=draft_pending and sequence fields."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        tracking = await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )

        assert tracking.enrollment_status == "draft_pending"
        assert tracking.is_enrolled is True
        assert tracking.sequence_id == test_sequence.id
        assert tracking.current_step == 1
        assert tracking.draft_message_id == draft_id

    @pytest.mark.asyncio
    async def test_unenroll_contact(self, test_user, test_contact, test_sequence):
        """Unenroll clears enrollment fields but preserves temperature."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )

        tracking = await contact_tracking_dao.unenroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert tracking.enrollment_status == "exhausted"  # Terminal status preserved
        assert tracking.is_enrolled is False
        assert tracking.sequence_id is None
        assert tracking.current_step == 0
        assert tracking.draft_message_id is None
        assert tracking.temperature == "cold"  # Unchanged

    @pytest.mark.asyncio
    async def test_mark_sent(self, test_user, test_contact, test_sequence):
        """Mark draft as sent updates enrollment_status and schedules next step."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )

        next_step_at = datetime.now(timezone.utc) + timedelta(days=3)
        tracking = await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=test_contact.id,
            next_step_at=next_step_at,
        )

        assert tracking.enrollment_status == "awaiting_response"
        assert tracking.is_enrolled is True
        assert tracking.times_contacted == 1  # Incremented
        assert tracking.last_contacted_at is not None
        assert tracking.next_step_at is not None
        assert tracking.draft_message_id is None

    @pytest.mark.asyncio
    async def test_advance_step(self, test_user, test_contact, test_sequence):
        """Advance to next step creates new draft."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft messages for FK constraint
        draft_id_1 = await create_draft_message(test_user.id, test_contact.id)
        draft_id_2 = await create_draft_message(test_user.id, test_contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id_1,
        )
        await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) + timedelta(days=3),
        )

        # Advance to step 2
        tracking = await contact_tracking_dao.advance_step(
            user_id=test_user.id,
            contact_id=test_contact.id,
            new_step=2,
            draft_message_id=draft_id_2,
        )

        assert tracking.enrollment_status == "draft_pending"
        assert tracking.current_step == 2
        assert tracking.draft_message_id == draft_id_2
        assert tracking.next_step_at is None

    @pytest.mark.asyncio
    async def test_mark_exhausted(self, test_user, test_contact, test_sequence):
        """Mark exhausted when sequence complete with no response."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )

        tracking = await contact_tracking_dao.mark_exhausted(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Exhausted = enrollment cleared, temperature unchanged
        assert tracking.enrollment_status is None
        assert tracking.is_enrolled is False
        assert tracking.sequence_id is None
        assert tracking.temperature == "cold"

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts(self, test_user, test_company, test_sequence):
        """Get all contacts enrolled in a sequence."""
        from melting.core.dao.companies_dao import companies_dao

        contact1 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "source": "apollo",
        })
        contact2 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "source": "apollo",
        })

        # Track and enroll both
        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact1.id
        )
        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact2.id
        )

        # Create draft messages for FK constraint
        draft_id_1 = await create_draft_message(test_user.id, contact1.id)
        draft_id_2 = await create_draft_message(test_user.id, contact2.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=contact1.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id_1,
        )
        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=contact2.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id_2,
        )

        enrolled = await contact_tracking_dao.get_enrolled_contacts(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
        )

        assert len(enrolled) == 2
        names = [c["first_name"] for c in enrolled]
        assert "Alice" in names
        assert "Bob" in names

    @pytest.mark.asyncio
    async def test_get_contacts_ready_for_next_step(
        self, test_user, test_company, test_sequence
    ):
        """Get contacts where next_step_at has passed."""
        from melting.core.dao.companies_dao import companies_dao

        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Ready",
            "email": "ready@test.com",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact.id
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )
        # Mark sent with next_step in the past
        await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=contact.id,
            next_step_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        ready = await contact_tracking_dao.get_contacts_ready_for_next_step()

        assert len(ready) == 1
        assert ready[0]["first_name"] == "Ready"


class TestContactActivities:
    """Tests for contact activity timeline operations."""

    @pytest.mark.asyncio
    async def test_create_activity(self, test_user, test_contact):
        """Create contact activity event."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        activity = await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Sent initial outreach",
            notes="Personalized message about their blog post",
        )

        assert activity is not None
        assert activity.activity_type == "email_sent"
        assert activity.title == "Sent initial outreach"

    @pytest.mark.asyncio
    async def test_create_activity_with_message_id(self, test_user, test_contact):
        """Create activity linked to a message."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create message for FK constraint
        message_id = await create_draft_message(test_user.id, test_contact.id)

        activity = await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Sent follow-up",
            message_id=message_id,
        )

        assert activity.message_id == message_id

    @pytest.mark.asyncio
    async def test_get_activities(self, test_user, test_contact):
        """Get activity timeline for a contact."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="tracked",
            title="Added to tracking",
        )
        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="email_sent",
            title="Sent message",
        )

        activities = await contact_tracking_dao.get_activities(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert len(activities) == 2

    @pytest.mark.asyncio
    async def test_get_activities_for_company(self, test_user, test_company):
        """Get all contact activities for a company."""
        from melting.core.dao.companies_dao import companies_dao

        contact1 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "source": "apollo",
        })
        contact2 = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact1.id
        )
        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact2.id
        )

        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=contact1.id,
            activity_type="email_sent",
            title="Emailed Alice",
        )
        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=contact2.id,
            activity_type="email_sent",
            title="Emailed Bob",
        )

        activities = await contact_tracking_dao.get_activities_for_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(activities) == 2

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, test_user, test_company):
        """Get recent activities across all contacts."""
        from melting.core.dao.companies_dao import companies_dao

        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id, contact_id=contact.id
        )

        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=contact.id,
            activity_type="response_received",
            title="Alice replied",
        )

        activities = await contact_tracking_dao.get_recent_activities(
            user_id=test_user.id,
            limit=10,
        )

        assert len(activities) == 1
        assert activities[0]["company_name"] == test_company.name


class TestEnrollmentWorkflow:
    """End-to-end sequence enrollment workflow."""

    @pytest.mark.asyncio
    async def test_full_enrollment_workflow(
        self, test_user, test_company, test_contact, test_sequence
    ):
        """Complete enrollment: track -> enroll -> send -> advance -> exhaust."""
        # Create draft messages for FK constraint
        draft_id_1 = await create_draft_message(test_user.id, test_contact.id)
        draft_id_2 = await create_draft_message(test_user.id, test_contact.id)

        # 1. Track contact
        tracking = await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        assert tracking.temperature == "cold"
        assert tracking.enrollment_status is None
        assert tracking.is_enrolled is False

        # 2. Enroll in sequence
        tracking = await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id_1,
        )
        assert tracking.enrollment_status == "draft_pending"
        assert tracking.is_enrolled is True
        assert tracking.current_step == 1

        # 3. Send step 1
        tracking = await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) + timedelta(days=3),
        )
        assert tracking.enrollment_status == "awaiting_response"
        assert tracking.is_enrolled is True
        assert tracking.times_contacted == 1

        # 4. Advance to step 2
        tracking = await contact_tracking_dao.advance_step(
            user_id=test_user.id,
            contact_id=test_contact.id,
            new_step=2,
            draft_message_id=draft_id_2,
        )
        assert tracking.enrollment_status == "draft_pending"
        assert tracking.current_step == 2

        # 5. Send step 2
        tracking = await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        assert tracking.enrollment_status == "awaiting_response"
        assert tracking.times_contacted == 2

        # 6. No response - mark exhausted
        tracking = await contact_tracking_dao.mark_exhausted(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        assert tracking.enrollment_status is None
        assert tracking.is_enrolled is False
        assert tracking.temperature == "cold"

    @pytest.mark.asyncio
    async def test_engagement_workflow(
        self, test_user, test_contact, test_sequence
    ):
        """Workflow when contact responds (warm relationship)."""
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        # Create draft message for FK constraint
        draft_id = await create_draft_message(test_user.id, test_contact.id)

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft_id,
        )
        await contact_tracking_dao.mark_sent(
            user_id=test_user.id,
            contact_id=test_contact.id,
            next_step_at=datetime.now(timezone.utc) + timedelta(days=3),
        )

        # Contact responds - update temperature to warm and clear enrollment
        await contact_tracking_dao.update_response_timestamp(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_tracking_dao.update_temperature(
            user_id=test_user.id,
            contact_id=test_contact.id,
            temperature="warm",
        )
        tracking = await contact_tracking_dao.clear_enrollment(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        assert tracking.temperature == "warm"
        assert tracking.last_response_at is not None
        # No longer enrolled after response
        assert tracking.is_enrolled is False
        assert tracking.enrollment_status is None


class TestContactsNeedingFollowup:
    """Tests for getting contacts who replied but we haven't responded to."""

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup(self, test_user, test_company):
        """Returns contacts where last_response_at > last_contacted_at."""
        from melting.core.dao.companies_dao import companies_dao

        # Create a contact
        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "last_name": "Responder",
            "email": "alice@test.com",
            "source": "apollo",
        })

        # Track the contact
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Simulate: we contacted them first
        await contact_tracking_dao.increment_times_contacted(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Simulate: they responded after we contacted them
        await contact_tracking_dao.update_response_timestamp(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Should appear in needing followup
        results = await contact_tracking_dao.get_contacts_needing_followup(test_user.id)

        assert len(results) == 1
        assert results[0]["contact_id"] == contact.id
        assert results[0]["first_name"] == "Alice"
        assert results[0]["last_response_at"] is not None

    @pytest.mark.asyncio
    async def test_excludes_contacts_we_already_responded_to(self, test_user, test_company):
        """Excludes contacts where we've already responded (last_contacted_at > last_response_at)."""
        from melting.core.dao.companies_dao import companies_dao

        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "last_name": "Handled",
            "email": "bob@test.com",
            "source": "apollo",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Simulate: we contacted them
        await contact_tracking_dao.increment_times_contacted(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Simulate: they responded
        await contact_tracking_dao.update_response_timestamp(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Simulate: we responded back (contacted them again)
        await contact_tracking_dao.increment_times_contacted(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # Should NOT appear - we already responded
        results = await contact_tracking_dao.get_contacts_needing_followup(test_user.id)
        contact_ids = [r["contact_id"] for r in results]
        assert contact.id not in contact_ids

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_contacts_need_followup(self, test_user, test_company):
        """Returns empty list when no contacts have unanswered replies."""
        from melting.core.dao.companies_dao import companies_dao

        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Charlie",
            "last_name": "NoReply",
            "email": "charlie@test.com",
            "source": "apollo",
        })

        # Track but no responses
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        # No responses, so nothing to follow up on
        results = await contact_tracking_dao.get_contacts_needing_followup(test_user.id)

        # Filter to just this contact (other tests may have left data)
        our_contacts = [r for r in results if r["contact_id"] == contact.id]
        assert len(our_contacts) == 0
