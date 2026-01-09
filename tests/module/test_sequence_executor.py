"""Unit tests for SequenceExecutor."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch

from melting.core.dao.models import (
    CompanySequence,
    EnrollmentStatus,
    PersonalizationLevel,
    SequenceEnrollment,
    SequenceStatus,
    SequenceStep,
    SequenceTemplateType,
)
from melting.core.outreach.sequence_executor import SequenceExecutor


def create_mock_sequence(
    sequence_id: str = "seq-123",
    user_id: str = "user-123",
    company_id: str = "company-123",
    status: str = SequenceStatus.ACTIVE,
    steps: list = None,
) -> CompanySequence:
    """Create a mock CompanySequence for testing."""
    now = datetime.utcnow()
    if steps is None:
        steps = [
            SequenceStep(
                step_number=1,
                delay_days=0,
                email_type="initial",
                use_personalization=True,
            ),
            SequenceStep(
                step_number=2,
                delay_days=4,
                email_type="followup_1",
                use_personalization=False,
                subject_template="Re: {{original_subject}}",
                body_template="Hi {{contact_first_name}}, following up.",
            ),
        ]
    return CompanySequence(
        id=sequence_id,
        user_id=user_id,
        company_id=company_id,
        name="Test Sequence",
        template_type=SequenceTemplateType.STANDARD_OUTREACH,
        status=status,
        personalization_level=PersonalizationLevel.LIGHT,
        steps=steps,
        enrolled_count=1,
        completed_count=0,
        responded_count=0,
        pending_draft_count=0,
        created_at=now,
        updated_at=now,
    )


def create_mock_enrollment(
    enrollment_id: str = "enroll-123",
    sequence_id: str = "seq-123",
    contact_id: str = "contact-123",
    current_step: int = 1,
    status: EnrollmentStatus = EnrollmentStatus.ACTIVE,
    original_subject: str = None,
) -> SequenceEnrollment:
    """Create a mock SequenceEnrollment for testing."""
    now = datetime.utcnow()
    return SequenceEnrollment(
        id=enrollment_id,
        sequence_id=sequence_id,
        contact_id=contact_id,
        current_step=current_step,
        status=status,
        original_subject=original_subject,
        enrolled_at=now,
        error_count=0,
    )


def create_mock_contact():
    """Create a mock contact dict."""
    return {
        "id": "contact-123",
        "company_id": "company-123",
        "first_name": "John",
        "last_name": "Doe",
        "email": "john@example.com",
        "title": "Engineering Manager",
    }


def create_mock_company():
    """Create a mock company object."""
    from unittest.mock import MagicMock

    company = MagicMock()
    company.id = "company-123"
    company.name = "Acme Corp"
    return company


def create_mock_user():
    """Create a mock user object."""
    from unittest.mock import MagicMock

    user = MagicMock()
    user.id = "user-123"
    user.first_name = "Jane"
    user.last_name = "Smith"
    return user


class TestSequenceExecutorGenerateDrafts:
    """Tests for draft generation."""

    @pytest.mark.asyncio
    async def test_generate_pending_drafts_empty(self):
        """Test generate_pending_drafts with no ready enrollments."""
        executor = SequenceExecutor()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao:
            # Mock inbox scanning
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])
            # Mock auto-exhaust
            mock_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])
            mock_dao.get_enrollments_ready_for_draft = AsyncMock(return_value=[])

            result = await executor.generate_pending_drafts()

            assert result["generated"] == 0
            assert result["skipped"] == 0
            assert result["errors"] == 0
            assert result["total_processed"] == 0

    @pytest.mark.asyncio
    async def test_generate_pending_drafts_success(self):
        """Test successful draft generation."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment()
        mock_sequence = create_mock_sequence()
        mock_contact = create_mock_contact()
        mock_company = create_mock_company()
        mock_user = create_mock_user()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_seq_dao, patch(
            "melting.core.outreach.sequence_executor.contacts_dao"
        ) as mock_contacts_dao, patch(
            "melting.core.outreach.sequence_executor.companies_dao"
        ) as mock_companies_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao, patch(
            "melting.core.outreach.sequence_executor.inbox_monitoring"
        ) as mock_inbox, patch(
            "melting.core.outreach.sequence_executor.message_manager"
        ) as mock_message_manager:
            # Mock inbox scanning (called before draft generation)
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])

            # Mock auto-exhaust
            mock_seq_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            mock_seq_dao.get_enrollments_ready_for_draft = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_seq_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)
            mock_seq_dao.update_enrollment_draft = AsyncMock()
            mock_seq_dao.increment_pending_draft_count = AsyncMock()

            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_users_dao.get_user_context = AsyncMock(return_value={
                "first_name": "Test",
                "last_name": "User",
                "linkedin_url": None,
                "github_username": None,
                "gmail_email": "test@example.com",
                "resume_text": None,
                "preferences": {},
                "ai_profile": None
            })
            mock_seq_dao.set_enrollment_error = AsyncMock()

            # Mock message_manager.create_draft to return a draft result
            mock_message_manager.create_draft = AsyncMock(return_value={
                "draft": {"id": "draft-msg-123"},
                "action": "created"
            })

            result = await executor.generate_pending_drafts()

            assert result["generated"] == 1
            assert result["errors"] == 0
            mock_seq_dao.update_enrollment_draft.assert_called_once()
            mock_seq_dao.increment_pending_draft_count.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_draft_sequence_not_active(self):
        """Test draft generation skipped for inactive sequence."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment()
        mock_sequence = create_mock_sequence(status=SequenceStatus.PAUSED)

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao:
            # Mock inbox scanning
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])
            # Mock auto-exhaust
            mock_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            mock_dao.get_enrollments_ready_for_draft = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)

            result = await executor.generate_pending_drafts()

            assert result["generated"] == 0
            assert result["skipped"] == 1

    @pytest.mark.asyncio
    async def test_generate_draft_past_last_step_skips(self):
        """Test enrollment past last step is skipped (handled by auto_exhaust)."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment(current_step=3)  # Past 2 steps
        mock_sequence = create_mock_sequence()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao:
            # Mock inbox scanning (called before draft generation)
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])

            mock_dao.get_enrollments_ready_for_draft = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)
            mock_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            result = await executor.generate_pending_drafts()

            # Should skip - not complete (handled by auto_exhaust_expired_enrollments)
            assert result["skipped"] == 1
            # complete_enrollment should NOT be called here anymore
            mock_dao.complete_enrollment.assert_not_called()


class TestSequenceExecutorDraftContent:
    """Tests for draft content generation."""

    @pytest.mark.asyncio
    async def test_generate_initial_email(self):
        """Test generating initial email draft."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment(current_step=1)
        mock_sequence = create_mock_sequence()
        mock_contact = create_mock_contact()
        mock_company = create_mock_company()
        mock_user = create_mock_user()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_seq_dao, patch(
            "melting.core.outreach.sequence_executor.contacts_dao"
        ) as mock_contacts_dao, patch(
            "melting.core.outreach.sequence_executor.companies_dao"
        ) as mock_companies_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao, patch(
            "melting.core.outreach.sequence_executor.message_manager"
        ) as mock_message_manager:
            mock_seq_dao.get_enrollment_by_id = AsyncMock(return_value=mock_enrollment)
            mock_seq_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)
            mock_seq_dao.update_enrollment_draft = AsyncMock()
            mock_seq_dao.increment_pending_draft_count = AsyncMock()

            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_users_dao.get_user_context = AsyncMock(return_value={
                "first_name": "Jane",
                "last_name": "Smith",
                "linkedin_url": None,
                "github_username": None,
                "gmail_email": "jane@example.com",
                "resume_text": None,
                "preferences": {},
                "ai_profile": None
            })

            # Mock message_manager.create_draft to return a draft result
            mock_message_manager.create_draft = AsyncMock(return_value={
                "draft": {"id": "draft-msg-123"},
                "action": "created"
            })

            draft = await executor.generate_draft_for_enrollment("enroll-123")

            assert draft is not None
            assert "Acme Corp" in draft["subject"]
            assert "John" in draft["body"]
            assert "Jane" in draft["body"]

    @pytest.mark.asyncio
    async def test_generate_followup_email(self):
        """Test generating follow-up email draft."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment(
            current_step=2,
            original_subject="Interested in Acme Corp",
        )
        mock_sequence = create_mock_sequence()
        mock_contact = create_mock_contact()
        mock_company = create_mock_company()
        mock_user = create_mock_user()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_seq_dao, patch(
            "melting.core.outreach.sequence_executor.contacts_dao"
        ) as mock_contacts_dao, patch(
            "melting.core.outreach.sequence_executor.companies_dao"
        ) as mock_companies_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao, patch(
            "melting.core.outreach.sequence_executor.message_manager"
        ) as mock_message_manager:
            mock_seq_dao.get_enrollment_by_id = AsyncMock(return_value=mock_enrollment)
            mock_seq_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)
            mock_seq_dao.update_enrollment_draft = AsyncMock()
            mock_seq_dao.increment_pending_draft_count = AsyncMock()

            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_users_dao.get_user_context = AsyncMock(return_value={
                "first_name": "Jane",
                "last_name": "Smith",
                "linkedin_url": None,
                "github_username": None,
                "gmail_email": "jane@example.com",
                "resume_text": None,
                "preferences": {},
                "ai_profile": None
            })

            # Mock message_manager.create_draft to return a draft result
            mock_message_manager.create_draft = AsyncMock(return_value={
                "draft": {"id": "draft-msg-123"},
                "action": "created"
            })

            draft = await executor.generate_draft_for_enrollment("enroll-123")

            assert draft is not None
            assert "Re:" in draft["subject"]


class TestSequenceExecutorErrorHandling:
    """Tests for error handling."""

    @pytest.mark.asyncio
    async def test_handle_generation_error(self):
        """Test error handling during generation."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao:
            # Mock inbox scanning
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])
            # Mock auto-exhaust
            mock_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            mock_dao.get_enrollments_ready_for_draft = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_dao.get_sequence_by_id = AsyncMock(
                side_effect=Exception("Database error")
            )
            mock_dao.set_enrollment_error = AsyncMock()

            result = await executor.generate_pending_drafts()

            assert result["errors"] == 1
            mock_dao.set_enrollment_error.assert_called_once()

    @pytest.mark.asyncio
    async def test_missing_contact_skips(self):
        """Test that missing contact skips enrollment."""
        executor = SequenceExecutor()

        mock_enrollment = create_mock_enrollment()
        mock_sequence = create_mock_sequence()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_seq_dao, patch(
            "melting.core.outreach.sequence_executor.contacts_dao"
        ) as mock_contacts_dao, patch(
            "melting.core.outreach.sequence_executor.companies_dao"
        ) as mock_companies_dao, patch(
            "melting.core.outreach.sequence_executor.users_dao"
        ) as mock_users_dao, patch(
            "melting.core.outreach.sequence_executor.inbox_monitoring"
        ) as mock_inbox:
            # Mock inbox scanning (called before draft generation)
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])
            # Mock auto-exhaust
            mock_seq_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            mock_seq_dao.get_enrollments_ready_for_draft = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_seq_dao.get_sequence_by_id = AsyncMock(return_value=mock_sequence)

            mock_contacts_dao.get_by_id = AsyncMock(return_value=None)
            mock_companies_dao.get_by_id = AsyncMock(return_value=create_mock_company())
            mock_users_dao.get_by_id = AsyncMock(return_value=create_mock_user())
            mock_users_dao.get_user_context = AsyncMock(return_value={
                "first_name": "Test",
                "last_name": "User",
                "linkedin_url": None,
                "github_username": None,
                "gmail_email": "test@example.com",
                "resume_text": None,
                "preferences": {},
                "ai_profile": None
            })

            result = await executor.generate_pending_drafts()

            assert result["skipped"] == 1


class TestSequenceExecutorAutoExhaust:
    """Tests for auto_exhaust_expired_enrollments."""

    @pytest.mark.asyncio
    async def test_auto_exhaust_no_expired_enrollments(self):
        """Test auto_exhaust with no expired enrollments."""
        executor = SequenceExecutor()

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao:
            mock_dao.get_enrollments_past_response_window = AsyncMock(return_value=[])

            result = await executor.auto_exhaust_expired_enrollments()

            assert result["exhausted"] == 0
            assert result["errors"] == 0

    @pytest.mark.asyncio
    async def test_auto_exhaust_exhausts_past_last_step(self):
        """Test auto_exhaust marks past-last-step enrollments as EXHAUSTED."""
        executor = SequenceExecutor()

        # Enrollment is on step 3 of 2-step sequence (past last step)
        mock_enrollment_data = {
            "enrollment_id": "enroll-123",
            "sequence_id": "seq-123",
            "contact_id": "contact-123",
            "current_step": 3,  # Past 2 steps
            "steps": [
                {"step_number": 1, "delay_days": 0, "email_type": "initial"},
                {"step_number": 2, "delay_days": 4, "email_type": "followup"},
            ],
            "user_id": "user-123",
            "company_id": "company-123",
            "is_engaged": False,
        }

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao:
            mock_dao.get_enrollments_past_response_window = AsyncMock(
                return_value=[mock_enrollment_data]
            )
            mock_dao.complete_enrollment = AsyncMock()
            mock_dao.increment_completed_count = AsyncMock()

            result = await executor.auto_exhaust_expired_enrollments()

            assert result["exhausted"] == 1
            assert result["errors"] == 0
            mock_dao.complete_enrollment.assert_called_once()
            mock_dao.increment_completed_count.assert_called_once_with("seq-123", 1)

    @pytest.mark.asyncio
    async def test_auto_exhaust_skips_not_past_last_step(self):
        """Test auto_exhaust skips enrollments still on a valid step."""
        executor = SequenceExecutor()

        # Enrollment is on step 2 of 3-step sequence (not past last step)
        mock_enrollment_data = {
            "enrollment_id": "enroll-123",
            "sequence_id": "seq-123",
            "contact_id": "contact-123",
            "current_step": 2,  # Still on valid step
            "steps": [
                {"step_number": 1, "delay_days": 0, "email_type": "initial"},
                {"step_number": 2, "delay_days": 4, "email_type": "followup"},
                {"step_number": 3, "delay_days": 7, "email_type": "final"},
            ],
            "user_id": "user-123",
            "company_id": "company-123",
            "is_engaged": False,
        }

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao:
            mock_dao.get_enrollments_past_response_window = AsyncMock(
                return_value=[mock_enrollment_data]
            )
            mock_dao.complete_enrollment = AsyncMock()

            result = await executor.auto_exhaust_expired_enrollments()

            # Should not exhaust since not past last step
            assert result["exhausted"] == 0
            mock_dao.complete_enrollment.assert_not_called()

    @pytest.mark.asyncio
    async def test_auto_exhaust_handles_json_string_steps(self):
        """Test auto_exhaust handles steps as JSON string."""
        executor = SequenceExecutor()

        import json

        # Steps as JSON string (as returned from database)
        steps_json = json.dumps([
            {"step_number": 1, "delay_days": 0, "email_type": "initial"},
            {"step_number": 2, "delay_days": 4, "email_type": "followup"},
        ])

        mock_enrollment_data = {
            "enrollment_id": "enroll-123",
            "sequence_id": "seq-123",
            "contact_id": "contact-123",
            "current_step": 3,  # Past 2 steps
            "steps": steps_json,  # JSON string
            "user_id": "user-123",
            "company_id": "company-123",
            "is_engaged": False,
        }

        with patch(
            "melting.core.outreach.sequence_executor.sequences_dao"
        ) as mock_dao:
            mock_dao.get_enrollments_past_response_window = AsyncMock(
                return_value=[mock_enrollment_data]
            )
            mock_dao.complete_enrollment = AsyncMock()
            mock_dao.increment_completed_count = AsyncMock()

            result = await executor.auto_exhaust_expired_enrollments()

            assert result["exhausted"] == 1
            mock_dao.complete_enrollment.assert_called_once()


