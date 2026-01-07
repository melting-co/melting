"""Unit tests for SequenceManager."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.models import (
    CompanySequence,
    EnrollmentStatus,
    PersonalizationLevel,
    SequenceEnrollment,
    SequenceStatus,
    SequenceStep,
    SequenceTemplateType,
)
from melting.core.exceptions import ValidationException
from melting.core.outreach.sequence_manager import (
    CreateSequenceRequest,
    SequenceManager,
    UpdateSequenceRequest,
)


def create_mock_sequence(
    sequence_id: str = "seq-123",
    user_id: str = "user-123",
    company_id: str = "company-123",
    name: str = "Standard Outreach",
    template_type: str = SequenceTemplateType.STANDARD_OUTREACH,
    status: str = SequenceStatus.DRAFT,
    personalization_level: str = PersonalizationLevel.LIGHT,
    enrolled_count: int = 0,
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
                body_template="Follow up template",
            ),
        ]
    return CompanySequence(
        id=sequence_id,
        user_id=user_id,
        company_id=company_id,
        name=name,
        template_type=template_type,
        status=status,
        personalization_level=personalization_level,
        steps=steps,
        enrolled_count=enrolled_count,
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
    status: str = EnrollmentStatus.ACTIVE,
) -> SequenceEnrollment:
    """Create a mock SequenceEnrollment for testing."""
    now = datetime.utcnow()
    return SequenceEnrollment(
        id=enrollment_id,
        sequence_id=sequence_id,
        contact_id=contact_id,
        current_step=current_step,
        status=status,
        enrolled_at=now,
    )


class TestSequenceManagerCreate:
    """Tests for sequence creation."""

    @pytest.mark.asyncio
    async def test_create_sequence_success(self):
        """Test creating a sequence with default template."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(return_value=None)
            mock_sequences_dao.create_sequence = AsyncMock(
                return_value=create_mock_sequence()
            )

            request = CreateSequenceRequest(
                template_type=SequenceTemplateType.STANDARD_OUTREACH,
                personalization_level=PersonalizationLevel.LIGHT,
            )

            result = await manager.create_sequence(
                user_id="user-123",
                company_id="company-123",
                request=request,
            )

            assert result.id == "seq-123"
            assert result.status == SequenceStatus.DRAFT
            mock_sequences_dao.create_sequence.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_sequence_already_exists(self):
        """Test creating sequence when one already exists."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=create_mock_sequence()
            )

            request = CreateSequenceRequest()

            with pytest.raises(ValidationException, match="already exists"):
                await manager.create_sequence(
                    user_id="user-123",
                    company_id="company-123",
                    request=request,
                )

    @pytest.mark.asyncio
    async def test_create_sequence_with_custom_name(self):
        """Test creating sequence with custom name."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(return_value=None)
            mock_sequences_dao.create_sequence = AsyncMock(
                return_value=create_mock_sequence(name="My Custom Sequence")
            )

            request = CreateSequenceRequest(
                template_type=SequenceTemplateType.STANDARD_OUTREACH,
                name="My Custom Sequence",
            )

            result = await manager.create_sequence(
                user_id="user-123",
                company_id="company-123",
                request=request,
            )

            assert result.name == "My Custom Sequence"


class TestSequenceManagerActivate:
    """Tests for sequence activation."""

    @pytest.mark.asyncio
    async def test_activate_sequence_success(self):
        """Test activating a sequence with enrollments."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence(enrolled_count=1)
        mock_enrollment = create_mock_enrollment()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao, patch(
            "melting.core.outreach.sequence_executor.sequence_executor"
        ) as mock_executor:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollments_for_sequence = AsyncMock(
                return_value=[mock_enrollment]
            )
            mock_sequences_dao.advance_enrollment_step = AsyncMock(
                return_value=mock_enrollment
            )
            mock_sequences_dao.update_sequence_status = AsyncMock(
                return_value=create_mock_sequence(status=SequenceStatus.ACTIVE)
            )
            mock_executor.generate_draft_for_enrollment = AsyncMock(return_value=None)

            result = await manager.activate_sequence(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["sequence"].status == SequenceStatus.ACTIVE
            mock_sequences_dao.update_sequence_status.assert_called_once()

    @pytest.mark.asyncio
    async def test_activate_sequence_not_found(self):
        """Test activating non-existent sequence."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="not found"):
                await manager.activate_sequence(
                    user_id="user-123",
                    company_id="company-123",
                )

    @pytest.mark.asyncio
    async def test_activate_sequence_already_active(self):
        """Test activating already active sequence."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=create_mock_sequence(status=SequenceStatus.ACTIVE)
            )

            with pytest.raises(ValidationException, match="already active"):
                await manager.activate_sequence(
                    user_id="user-123",
                    company_id="company-123",
                )

    @pytest.mark.asyncio
    async def test_activate_sequence_no_enrollments(self):
        """Test activating sequence with no enrollments."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=create_mock_sequence(enrolled_count=0)
            )

            with pytest.raises(ValidationException, match="no enrollments"):
                await manager.activate_sequence(
                    user_id="user-123",
                    company_id="company-123",
                )


class TestSequenceManagerEnroll:
    """Tests for contact enrollment."""

    @pytest.mark.asyncio
    async def test_enroll_contacts_success(self):
        """Test enrolling contacts in a sequence."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()
        mock_contact = {
            "id": "contact-123",
            "company_id": "company-123",
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
        }

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao, patch(
            "melting.core.outreach.sequence_manager.contacts_dao"
        ) as mock_contacts_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_for_contact = AsyncMock(return_value=None)
            mock_sequences_dao.create_enrollment = AsyncMock(
                return_value=create_mock_enrollment()
            )
            mock_sequences_dao.increment_enrolled_count = AsyncMock()
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)

            result = await manager.enroll_contacts(
                user_id="user-123",
                company_id="company-123",
                contact_ids=["contact-123"],
            )

            assert result["enrolled_count"] == 1
            assert "contact-123" in result["enrolled"]
            mock_sequences_dao.increment_enrolled_count.assert_called_once()

    @pytest.mark.asyncio
    async def test_enroll_already_enrolled(self):
        """Test enrolling already enrolled contact."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_for_contact = AsyncMock(
                return_value=create_mock_enrollment()
            )

            result = await manager.enroll_contacts(
                user_id="user-123",
                company_id="company-123",
                contact_ids=["contact-123"],
            )

            assert result["enrolled_count"] == 0
            assert "contact-123" in result["already_enrolled"]

    @pytest.mark.asyncio
    async def test_enroll_contact_not_found(self):
        """Test enrolling non-existent contact."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao, patch(
            "melting.core.outreach.sequence_manager.contacts_dao"
        ) as mock_contacts_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_for_contact = AsyncMock(return_value=None)
            mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

            result = await manager.enroll_contacts(
                user_id="user-123",
                company_id="company-123",
                contact_ids=["contact-123"],
            )

            assert result["enrolled_count"] == 0
            assert len(result["errors"]) == 1
            assert result["errors"][0]["error"] == "Contact not found"

    @pytest.mark.asyncio
    async def test_enroll_contact_wrong_company(self):
        """Test enrolling contact from different company."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()
        mock_contact = {
            "id": "contact-123",
            "company_id": "other-company",  # Different company
            "first_name": "John",
        }

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao, patch(
            "melting.core.outreach.sequence_manager.contacts_dao"
        ) as mock_contacts_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_for_contact = AsyncMock(return_value=None)
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)

            result = await manager.enroll_contacts(
                user_id="user-123",
                company_id="company-123",
                contact_ids=["contact-123"],
            )

            assert result["enrolled_count"] == 0
            assert len(result["errors"]) == 1
            assert result["errors"][0]["error"] == "Wrong company"


class TestSequenceManagerPauseResume:
    """Tests for pause/resume functionality."""

    @pytest.mark.asyncio
    async def test_pause_sequence_success(self):
        """Test pausing a sequence."""
        manager = SequenceManager()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=create_mock_sequence(status=SequenceStatus.ACTIVE)
            )
            mock_sequences_dao.update_sequence_status = AsyncMock(
                return_value=create_mock_sequence(status=SequenceStatus.PAUSED)
            )

            result = await manager.pause_sequence(
                user_id="user-123",
                company_id="company-123",
            )

            assert result.status == SequenceStatus.PAUSED

    @pytest.mark.asyncio
    async def test_pause_enrollment_success(self):
        """Test pausing an enrollment."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()
        mock_enrollment = create_mock_enrollment()

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_by_id = AsyncMock(
                return_value=mock_enrollment
            )
            mock_sequences_dao.update_enrollment_status = AsyncMock(
                return_value=create_mock_enrollment(status=EnrollmentStatus.PAUSED)
            )

            result = await manager.pause_enrollment(
                user_id="user-123",
                company_id="company-123",
                enrollment_id="enroll-123",
            )

            assert result.status == EnrollmentStatus.PAUSED

    @pytest.mark.asyncio
    async def test_resume_enrollment_success(self):
        """Test resuming a paused enrollment."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()
        mock_enrollment = create_mock_enrollment(status=EnrollmentStatus.PAUSED)

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_by_id = AsyncMock(
                return_value=mock_enrollment
            )
            mock_sequences_dao.advance_enrollment_step = AsyncMock(
                return_value=create_mock_enrollment(status=EnrollmentStatus.ACTIVE)
            )

            result = await manager.resume_enrollment(
                user_id="user-123",
                company_id="company-123",
                enrollment_id="enroll-123",
            )

            assert result.status == EnrollmentStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_resume_enrollment_not_paused(self):
        """Test resuming non-paused enrollment fails."""
        manager = SequenceManager()

        mock_sequence = create_mock_sequence()
        mock_enrollment = create_mock_enrollment(status=EnrollmentStatus.ACTIVE)

        with patch(
            "melting.core.outreach.sequence_manager.sequences_dao"
        ) as mock_sequences_dao:
            mock_sequences_dao.get_sequence_for_company = AsyncMock(
                return_value=mock_sequence
            )
            mock_sequences_dao.get_enrollment_by_id = AsyncMock(
                return_value=mock_enrollment
            )

            with pytest.raises(ValidationException, match="not paused"):
                await manager.resume_enrollment(
                    user_id="user-123",
                    company_id="company-123",
                    enrollment_id="enroll-123",
                )


class TestSequenceManagerTemplates:
    """Tests for template functionality."""

    def test_get_available_templates(self):
        """Test getting available templates."""
        manager = SequenceManager()

        templates = manager.get_available_templates()

        assert len(templates) == 4
        types = [t["type"] for t in templates]
        assert SequenceTemplateType.STANDARD_OUTREACH in types
        assert SequenceTemplateType.WARM_INTRODUCTION in types
        assert SequenceTemplateType.POST_APPLICATION in types
        assert SequenceTemplateType.RECONNECTION in types


class TestSequenceManagerValidation:
    """Tests for validation logic."""

    def test_validate_steps_valid(self):
        """Test validation of valid steps."""
        manager = SequenceManager()

        steps = [
            SequenceStep(step_number=1, delay_days=0, email_type="initial"),
            SequenceStep(step_number=2, delay_days=4, email_type="followup"),
        ]

        # Should not raise
        manager._validate_steps(steps)

    def test_validate_steps_empty(self):
        """Test validation rejects empty steps."""
        manager = SequenceManager()

        with pytest.raises(ValidationException, match="at least 1 step"):
            manager._validate_steps([])

    def test_validate_steps_too_many(self):
        """Test validation rejects more than 5 steps."""
        manager = SequenceManager()

        steps = [
            SequenceStep(step_number=i + 1, delay_days=i, email_type="test")
            for i in range(6)
        ]

        with pytest.raises(ValidationException, match="more than 5 steps"):
            manager._validate_steps(steps)

    def test_validate_steps_invalid_number(self):
        """Test validation rejects wrong step numbers."""
        manager = SequenceManager()

        steps = [
            SequenceStep(step_number=1, delay_days=0, email_type="initial"),
            SequenceStep(step_number=3, delay_days=4, email_type="followup"),  # Wrong
        ]

        with pytest.raises(ValidationException, match="Invalid step number"):
            manager._validate_steps(steps)

    def test_validate_steps_no_delay(self):
        """Test validation rejects steps with no delay after first."""
        manager = SequenceManager()

        steps = [
            SequenceStep(step_number=1, delay_days=0, email_type="initial"),
            SequenceStep(step_number=2, delay_days=0, email_type="followup"),  # No delay
        ]

        with pytest.raises(ValidationException, match="at least 1 day delay"):
            manager._validate_steps(steps)
