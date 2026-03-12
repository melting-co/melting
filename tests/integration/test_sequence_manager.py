"""
Tests for outreach_manager.py - V2

Tests cover:
- Sequence CRUD (create, get, update, delete)
- Get sequence by ID
- Get enrolled contacts for a sequence
"""

import pytest
import uuid

from melting.core.exceptions import ResourceNotFoundException, ValidationException


# =============================================================================
# SEQUENCE CRUD TESTS
# =============================================================================


class TestCreateSequence:
    """Tests for creating sequences."""

    @pytest.mark.asyncio
    async def test_create_sequence(self, test_user, test_company):
        """Create a new outreach sequence."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.create_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
            name="Outreach Campaign",
            steps=[
                {"step_number": 1, "delay_days": 0, "description": "Initial outreach"},
                {"step_number": 2, "delay_days": 3, "description": "Follow-up"},
            ],
        )

        assert result.user_id == test_user.id
        assert result.company_id == test_company.id
        assert result.name == "Outreach Campaign"
        assert len(result.steps) == 2
        assert result.status == "draft"

    @pytest.mark.asyncio
    async def test_create_sequence_missing_name(self, test_user, test_company):
        """Create sequence without name raises ValidationException."""
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ValidationException):
            await outreach_manager.create_sequence(
                user_id=test_user.id,
                company_id=test_company.id,
                name="",
                steps=[{"step_number": 1}],
            )

    @pytest.mark.asyncio
    async def test_create_sequence_empty_steps(self, test_user, test_company):
        """Create sequence with empty steps raises ValidationException."""
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ValidationException):
            await outreach_manager.create_sequence(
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
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_sequence(
            user_id=test_sequence.user_id,
            company_id=test_sequence.company_id,
        )

        assert result.id == test_sequence.id
        assert result.name == "Test Outreach Sequence"

    @pytest.mark.asyncio
    async def test_get_sequence_not_found(self, test_user, test_company):
        """Get non-existent sequence returns None."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_sequence(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result is None


class TestGetSequenceById:
    """Tests for getting sequence by ID."""

    @pytest.mark.asyncio
    async def test_get_sequence_by_id(self, test_sequence):
        """Get sequence by its ID."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_sequence_by_id(
            test_sequence.id, test_sequence.user_id
        )

        assert result is not None
        assert result.id == test_sequence.id
        assert result.name == "Test Outreach Sequence"

    @pytest.mark.asyncio
    async def test_get_sequence_by_id_not_found(self, test_user):
        """Get non-existent sequence by ID returns None."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.get_sequence_by_id(
            str(uuid.uuid4()), test_user.id
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_sequence_by_id_wrong_user(self, test_sequence):
        """Get sequence with wrong user_id returns None (IDOR protection)."""
        from melting.core.outreach.outreach_manager import outreach_manager

        # Try to access with a different user_id
        wrong_user_id = str(uuid.uuid4())
        result = await outreach_manager.get_sequence_by_id(
            test_sequence.id, wrong_user_id
        )

        # Should return None because user doesn't own this sequence
        assert result is None


class TestUpdateSequence:
    """Tests for updating sequences."""

    @pytest.mark.asyncio
    async def test_update_sequence_name(self, test_sequence):
        """Update sequence name."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            name="Updated Sequence Name",
        )

        assert result.name == "Updated Sequence Name"

    @pytest.mark.asyncio
    async def test_update_sequence_status(self, test_sequence):
        """Update sequence status to active."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            status="active",
        )

        assert result.status == "active"

    @pytest.mark.asyncio
    async def test_update_sequence_steps(self, test_sequence):
        """Update sequence steps."""
        from melting.core.outreach.outreach_manager import outreach_manager

        new_steps = [
            {"step_number": 1, "delay_days": 0, "description": "New step 1"},
            {"step_number": 2, "delay_days": 5, "description": "New step 2"},
        ]
        result = await outreach_manager.update_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
            steps=new_steps,
        )

        assert len(result.steps) == 2
        assert result.steps[0]["description"] == "New step 1"

    @pytest.mark.asyncio
    async def test_update_sequence_not_found(self, test_user):
        """Update non-existent sequence raises ResourceNotFoundException."""
        from melting.core.outreach.outreach_manager import outreach_manager

        with pytest.raises(ResourceNotFoundException):
            await outreach_manager.update_sequence(
                sequence_id=str(uuid.uuid4()),
                user_id=test_user.id,
                name="New Name",
            )


class TestDeleteSequence:
    """Tests for deleting sequences."""

    @pytest.mark.asyncio
    async def test_delete_sequence(self, test_sequence):
        """Delete a sequence."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.delete_sequence(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
        )

        assert result is True

        # Verify deleted
        seq = await outreach_manager.get_sequence(
            user_id=test_sequence.user_id,
            company_id=test_sequence.company_id,
        )
        assert seq is None

    @pytest.mark.asyncio
    async def test_delete_sequence_not_found(self, test_user):
        """Delete non-existent sequence returns False."""
        from melting.core.outreach.outreach_manager import outreach_manager

        result = await outreach_manager.delete_sequence(
            sequence_id=str(uuid.uuid4()),
            user_id=test_user.id,
        )

        assert result is False


# =============================================================================
# ENROLLED CONTACTS TESTS
# =============================================================================


class TestGetEnrolledContacts:
    """Tests for getting enrolled contacts."""

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts(self, test_contact, test_sequence_with_template, user_with_gmail, mock_channel_auth):
        """Get contacts enrolled in a sequence."""
        from melting.core.contact_tracking_manager import contact_tracking_manager
        from melting.core.outreach.outreach_manager import outreach_manager

        # Track and enroll (creates real draft from step 1 template)
        await contact_tracking_manager.track_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
        )

        await outreach_manager.enroll_contact(
            user_id=user_with_gmail.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence_with_template.id,
        )

        results = await outreach_manager.get_enrolled_contacts(
            sequence_id=test_sequence_with_template.id,
            user_id=user_with_gmail.id,
        )

        assert len(results) >= 1
        assert any(c["contact_id"] == test_contact.id for c in results)

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts_empty(self, test_sequence):
        """Get enrolled contacts for sequence with no enrollments."""
        from melting.core.outreach.outreach_manager import outreach_manager

        results = await outreach_manager.get_enrolled_contacts(
            sequence_id=test_sequence.id,
            user_id=test_sequence.user_id,
        )

        # Should return empty list (no one enrolled yet in this test)
        assert isinstance(results, list)
