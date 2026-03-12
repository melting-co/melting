"""
Unit tests for SequenceManager.

Tests the pure state machine: sequence CRUD, enrollment state transitions,
clear_enrollment, mark_exhausted. All DAO calls are mocked.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.contacts import ContactTracking, ContactTrackingResponse
from melting.core.models.sequences import (
    AdvanceResult,
    EnrollmentResult,
    Sequence,
    SequenceResponse,
)
from melting.core.outreach.sequence_manager import SequenceManager


def _make_sequence(**overrides) -> Sequence:
    defaults = dict(
        id="seq-1",
        user_id="user-1",
        company_id="company-1",
        name="Test Sequence",
        status="active",
        steps=[
            {"step_number": 1, "delay_days": 0, "template_id": "tmpl-1"},
            {"step_number": 2, "delay_days": 3, "template_id": "tmpl-2"},
            {"step_number": 3, "delay_days": 5, "template_id": "tmpl-3"},
        ],
        final_response_window_days=7,
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return Sequence(**defaults)


def _make_tracking(**overrides) -> ContactTracking:
    defaults = dict(
        user_id="user-1",
        contact_id="contact-1",
        temperature="cold",
        is_starred=False,
        notes=None,
        tags=[],
        how_we_met=None,
        can_refer_me=False,
        times_contacted=0,
        last_contacted_at=None,
        last_response_at=None,
        sequence_id=None,
        enrollment_status=None,
        current_step=0,
        next_step_at=None,
        draft_message_id=None,
        error_message=None,
        error_count=0,
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return ContactTracking(**defaults)


@pytest.fixture
def mock_tracking_dao():
    with patch("melting.core.outreach.sequence_manager.contact_tracking_dao") as mock:
        yield mock


@pytest.fixture
def mock_messages_dao():
    with patch("melting.core.outreach.sequence_manager.outreach_messages_dao") as mock:
        yield mock


@pytest.fixture
def manager():
    return SequenceManager()


class TestCreateSequence:
    @pytest.mark.asyncio
    async def test_create_sequence(self, manager, mock_tracking_dao):
        seq = _make_sequence()
        mock_tracking_dao.create_sequence = AsyncMock(return_value=seq)

        result = await manager.create_sequence(
            user_id="user-1",
            company_id="company-1",
            name="Test Sequence",
            steps=[{"step_number": 1, "delay_days": 0}],
        )

        assert isinstance(result, SequenceResponse)
        assert result.id == "seq-1"
        assert result.name == "Test Sequence"
        mock_tracking_dao.create_sequence.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_create_sequence_missing_name(self, manager, mock_tracking_dao):
        with pytest.raises(ValidationException, match="Sequence name is required"):
            await manager.create_sequence(
                user_id="user-1",
                company_id="company-1",
                name="",
                steps=[{"step_number": 1}],
            )

    @pytest.mark.asyncio
    async def test_create_sequence_whitespace_name(self, manager, mock_tracking_dao):
        with pytest.raises(ValidationException, match="Sequence name is required"):
            await manager.create_sequence(
                user_id="user-1",
                company_id="company-1",
                name="   ",
                steps=[{"step_number": 1}],
            )

    @pytest.mark.asyncio
    async def test_create_sequence_empty_steps(self, manager, mock_tracking_dao):
        with pytest.raises(ValidationException, match="at least one step"):
            await manager.create_sequence(
                user_id="user-1",
                company_id="company-1",
                name="Test",
                steps=[],
            )

    @pytest.mark.asyncio
    async def test_create_sequence_strips_name(self, manager, mock_tracking_dao):
        seq = _make_sequence(name="Stripped")
        mock_tracking_dao.create_sequence = AsyncMock(return_value=seq)

        await manager.create_sequence(
            user_id="user-1",
            company_id="company-1",
            name="  Stripped  ",
            steps=[{"step_number": 1}],
        )

        call_kwargs = mock_tracking_dao.create_sequence.call_args[1]
        assert call_kwargs["name"] == "Stripped"


class TestGetSequence:
    @pytest.mark.asyncio
    async def test_get_sequence(self, manager, mock_tracking_dao):
        seq = _make_sequence()
        mock_tracking_dao.get_sequence = AsyncMock(return_value=seq)

        result = await manager.get_sequence("user-1", "company-1")

        assert isinstance(result, SequenceResponse)
        assert result.id == "seq-1"

    @pytest.mark.asyncio
    async def test_get_sequence_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_sequence = AsyncMock(return_value=None)

        result = await manager.get_sequence("user-1", "company-1")

        assert result is None


class TestGetSequenceById:
    @pytest.mark.asyncio
    async def test_get_sequence_by_id(self, manager, mock_tracking_dao):
        seq = _make_sequence()
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)

        result = await manager.get_sequence_by_id("seq-1", "user-1")

        assert isinstance(result, SequenceResponse)
        assert result.id == "seq-1"

    @pytest.mark.asyncio
    async def test_get_sequence_by_id_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=None)

        result = await manager.get_sequence_by_id("seq-999", "user-1")

        assert result is None


class TestUpdateSequence:
    @pytest.mark.asyncio
    async def test_update_sequence(self, manager, mock_tracking_dao):
        seq = _make_sequence(name="Updated")
        mock_tracking_dao.update_sequence = AsyncMock(return_value=seq)

        result = await manager.update_sequence("seq-1", "user-1", name="Updated")

        assert result.name == "Updated"

    @pytest.mark.asyncio
    async def test_update_sequence_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.update_sequence = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Sequence not found"):
            await manager.update_sequence("seq-999", "user-1", name="X")


class TestDeleteSequence:
    @pytest.mark.asyncio
    async def test_delete_sequence(self, manager, mock_tracking_dao):
        mock_tracking_dao.delete_sequence = AsyncMock(return_value=True)

        result = await manager.delete_sequence("seq-1", "user-1")

        assert result is True

    @pytest.mark.asyncio
    async def test_delete_sequence_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.delete_sequence = AsyncMock(return_value=False)

        result = await manager.delete_sequence("seq-999", "user-1")

        assert result is False


class TestGetEnrolledContacts:
    @pytest.mark.asyncio
    async def test_get_enrolled_contacts(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_enrolled_contacts = AsyncMock(
            return_value=[{"contact_id": "c-1"}, {"contact_id": "c-2"}]
        )

        result = await manager.get_enrolled_contacts("seq-1", "user-1")

        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts_empty(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_enrolled_contacts = AsyncMock(return_value=[])

        result = await manager.get_enrolled_contacts("seq-1", "user-1")

        assert result == []


class TestGetContactsReadyForNextStep:
    @pytest.mark.asyncio
    async def test_get_contacts_ready(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_contacts_ready_for_next_step = AsyncMock(
            return_value=[{"contact_id": "c-1", "next_step": 2}]
        )

        result = await manager.get_contacts_ready_for_next_step()

        assert len(result) == 1


class TestEnrollContact:
    @pytest.mark.asyncio
    async def test_enroll_contact(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        enrolled_tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
            current_step=1,
            draft_message_id="draft-1",
        )
        seq = _make_sequence()

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)
        mock_tracking_dao.enroll_contact = AsyncMock(return_value=enrolled_tracking)

        result = await manager.enroll_contact("user-1", "contact-1", "seq-1", "draft-1")

        assert isinstance(result, EnrollmentResult)
        assert result.template_id == "tmpl-1"
        assert result.step_number == 1
        assert result.tracking.enrollment_status == "draft_pending"
        assert result.tracking.draft_message_id == "draft-1"

    @pytest.mark.asyncio
    async def test_enroll_contact_not_tracked(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not tracked"):
            await manager.enroll_contact("user-1", "contact-1", "seq-1", "draft-1")

    @pytest.mark.asyncio
    async def test_enroll_contact_sequence_not_found(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Sequence not found"):
            await manager.enroll_contact("user-1", "contact-1", "seq-1", "draft-1")

    @pytest.mark.asyncio
    async def test_enroll_contact_no_steps(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        seq = _make_sequence(steps=[])
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)

        with pytest.raises(ValidationException, match="no steps"):
            await manager.enroll_contact("user-1", "contact-1", "seq-1", "draft-1")

    @pytest.mark.asyncio
    async def test_enroll_contact_step_missing_template(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        seq = _make_sequence(steps=[{"step_number": 1, "delay_days": 0}])
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)

        with pytest.raises(ValidationException, match="Step 1 has no template"):
            await manager.enroll_contact("user-1", "contact-1", "seq-1", "draft-1")


class TestUnenrollContact:
    @pytest.mark.asyncio
    async def test_unenroll_contact(self, manager, mock_tracking_dao, mock_messages_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
            draft_message_id="draft-1",
        )
        unenrolled = _make_tracking()

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_messages_dao.delete = AsyncMock(return_value=True)
        mock_tracking_dao.unenroll_contact = AsyncMock(return_value=unenrolled)
        mock_tracking_dao.create_activity = AsyncMock()

        result = await manager.unenroll_contact("user-1", "contact-1")

        assert isinstance(result, ContactTrackingResponse)
        assert result.sequence_id is None
        mock_messages_dao.delete.assert_awaited_once_with("draft-1", "user-1")
        mock_tracking_dao.create_activity.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_unenroll_contact_not_enrolled(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)

        with pytest.raises(ValidationException, match="not enrolled"):
            await manager.unenroll_contact("user-1", "contact-1")

    @pytest.mark.asyncio
    async def test_unenroll_contact_not_tracked(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="not enrolled"):
            await manager.unenroll_contact("user-1", "contact-1")

    @pytest.mark.asyncio
    async def test_unenroll_contact_no_draft(self, manager, mock_tracking_dao, mock_messages_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="awaiting_response",
            draft_message_id=None,
        )
        unenrolled = _make_tracking()

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.unenroll_contact = AsyncMock(return_value=unenrolled)
        mock_tracking_dao.create_activity = AsyncMock()

        result = await manager.unenroll_contact("user-1", "contact-1")

        assert isinstance(result, ContactTrackingResponse)
        mock_messages_dao.delete.assert_not_called()


class TestPauseEnrollment:
    @pytest.mark.asyncio
    async def test_pause_enrollment(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
        )
        paused = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="paused",
        )

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.pause_enrollment = AsyncMock(return_value=paused)
        mock_tracking_dao.create_activity = AsyncMock()

        result = await manager.pause_enrollment("user-1", "contact-1")

        assert result.enrollment_status == "paused"
        mock_tracking_dao.create_activity.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_pause_enrollment_not_enrolled(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)

        with pytest.raises(ValidationException, match="not enrolled"):
            await manager.pause_enrollment("user-1", "contact-1")

    @pytest.mark.asyncio
    async def test_pause_enrollment_already_paused(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="paused",
        )
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)

        with pytest.raises(ValidationException, match="already paused"):
            await manager.pause_enrollment("user-1", "contact-1")


class TestResumeEnrollment:
    @pytest.mark.asyncio
    async def test_resume_enrollment(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="paused",
        )
        resumed = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
        )

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.resume_enrollment = AsyncMock(return_value=resumed)
        mock_tracking_dao.create_activity = AsyncMock()

        result = await manager.resume_enrollment("user-1", "contact-1")

        assert result.enrollment_status != "paused"
        mock_tracking_dao.create_activity.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_resume_enrollment_not_paused(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
        )
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)

        with pytest.raises(ValidationException, match="not paused"):
            await manager.resume_enrollment("user-1", "contact-1")


class TestAdvanceStep:
    @pytest.mark.asyncio
    async def test_advance_step(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="awaiting_response",
            current_step=1,
        )
        advanced = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="draft_pending",
            current_step=2,
            draft_message_id="draft-2",
        )
        seq = _make_sequence()

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)
        mock_tracking_dao.advance_step = AsyncMock(return_value=advanced)

        result = await manager.advance_step("user-1", "contact-1", 2, "draft-2")

        assert isinstance(result, AdvanceResult)
        assert result.exhausted is False
        assert result.template_id == "tmpl-2"
        assert result.step_number == 2

    @pytest.mark.asyncio
    async def test_advance_step_not_tracked(self, manager, mock_tracking_dao):
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not tracked"):
            await manager.advance_step("user-1", "contact-1", 2, "draft-2")

    @pytest.mark.asyncio
    async def test_advance_step_not_enrolled(self, manager, mock_tracking_dao):
        tracking = _make_tracking()
        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="not enrolled"):
            await manager.advance_step("user-1", "contact-1", 2, "draft-2")

    @pytest.mark.asyncio
    async def test_advance_step_exhausted(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="awaiting_response",
            current_step=3,
        )
        exhausted = _make_tracking()
        seq = _make_sequence()

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)
        mock_tracking_dao.mark_exhausted = AsyncMock(return_value=exhausted)

        result = await manager.advance_step("user-1", "contact-1", 4, None)

        assert isinstance(result, AdvanceResult)
        assert result.exhausted is True
        assert result.template_id is None
        mock_tracking_dao.mark_exhausted.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_advance_step_missing_template(self, manager, mock_tracking_dao):
        tracking = _make_tracking(
            sequence_id="seq-1",
            enrollment_status="awaiting_response",
            current_step=1,
        )
        seq = _make_sequence(steps=[
            {"step_number": 1, "delay_days": 0, "template_id": "tmpl-1"},
            {"step_number": 2, "delay_days": 3},
        ])

        mock_tracking_dao.get_tracked_contact = AsyncMock(return_value=tracking)
        mock_tracking_dao.get_sequence_by_id = AsyncMock(return_value=seq)

        with pytest.raises(ValidationException, match="Step 2 has no template"):
            await manager.advance_step("user-1", "contact-1", 2, "draft-2")


class TestClearEnrollment:
    @pytest.mark.asyncio
    async def test_clear_enrollment(self, manager, mock_tracking_dao):
        cleared = _make_tracking()
        mock_tracking_dao.clear_enrollment = AsyncMock(return_value=cleared)

        result = await manager.clear_enrollment("user-1", "contact-1")

        assert isinstance(result, ContactTrackingResponse)
        assert result.sequence_id is None

    @pytest.mark.asyncio
    async def test_clear_enrollment_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.clear_enrollment = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await manager.clear_enrollment("user-1", "contact-1")


class TestMarkExhausted:
    @pytest.mark.asyncio
    async def test_mark_exhausted(self, manager, mock_tracking_dao):
        exhausted = _make_tracking()
        mock_tracking_dao.mark_exhausted = AsyncMock(return_value=exhausted)
        mock_tracking_dao.create_activity = AsyncMock()

        result = await manager.mark_exhausted("user-1", "contact-1")

        assert isinstance(result, ContactTrackingResponse)
        mock_tracking_dao.create_activity.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_mark_exhausted_not_found(self, manager, mock_tracking_dao):
        mock_tracking_dao.mark_exhausted = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await manager.mark_exhausted("user-1", "contact-1")


