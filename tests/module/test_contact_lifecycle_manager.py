"""Module tests for ContactLifecycleManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.outreach.contact_lifecycle_manager import ContactLifecycleManager
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


# ============================================
# CONTACT TRACKING TESTS
# ============================================


class TestContactLifecycleManagerContactTracking:
    """Test contact tracking functionality"""

    @pytest.mark.asyncio
    async def test_track_contact_success(self):
        """Test tracking a contact"""
        manager = ContactLifecycleManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_contacts_dao.track_contact = AsyncMock(return_value={
                "contact_id": "contact-123",
                "user_id": "user-123",
            })

            result = await manager.track_contact("user-123", "contact-123")

            assert result["contact_id"] == "contact-123"
            mock_contacts_dao.track_contact.assert_called_once_with(
                user_id="user-123",
                contact_id="contact-123",
                notes=None,
                last_activity_date=None,
            )

    @pytest.mark.asyncio
    async def test_track_contact_with_notes(self):
        """Test tracking a contact with notes"""
        manager = ContactLifecycleManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_contacts_dao.track_contact = AsyncMock(return_value={
                "contact_id": "contact-123",
                "notes": "Met at conference",
            })

            result = await manager.track_contact(
                "user-123", "contact-123", notes="Met at conference"
            )

            assert result["notes"] == "Met at conference"

    @pytest.mark.asyncio
    async def test_track_contact_not_found(self):
        """Test tracking non-existent contact raises ResourceNotFoundException"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact not found"):
                await manager.track_contact("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_track_contact_empty_id(self):
        """Test tracking with empty contact ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.track_contact("user-123", "")

    @pytest.mark.asyncio
    async def test_untrack_contact_success(self):
        """Test untracking a contact"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.untrack_contact = AsyncMock(return_value=True)

            result = await manager.untrack_contact("user-123", "contact-123")

            assert result is True

    @pytest.mark.asyncio
    async def test_untrack_contact_empty_id(self):
        """Test untracking with empty contact ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.untrack_contact("user-123", "")

    @pytest.mark.asyncio
    async def test_update_contact_tracking_success(self):
        """Test updating contact tracking notes"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_contact_tracking = AsyncMock(return_value={
                "contact_id": "contact-123",
                "notes": "Updated notes",
            })

            result = await manager.update_contact_tracking(
                "user-123", "contact-123", notes="Updated notes"
            )

            assert result["notes"] == "Updated notes"

    @pytest.mark.asyncio
    async def test_update_contact_tracking_not_found(self):
        """Test updating non-existent contact tracking"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_contact_tracking = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
                await manager.update_contact_tracking(
                    "user-123", "contact-123", notes="New notes"
                )

    @pytest.mark.asyncio
    async def test_update_contact_tracking_empty_id(self):
        """Test updating with empty contact ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.update_contact_tracking("user-123", "", notes="Notes")

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_success(self):
        """Test getting tracked contacts"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_user_contacts = AsyncMock(return_value=[
                {"contact_id": "contact-1"},
                {"contact_id": "contact-2"},
            ])

            result = await manager.get_tracked_contacts("user-123")

            assert len(result) == 2


# ============================================
# RESPONSE TRACKING TESTS
# ============================================


class TestContactLifecycleManagerSetLastResponseAt:
    """Test set_last_response_at functionality"""

    @pytest.mark.asyncio
    async def test_set_last_response_at_success(self):
        """Test recording when a contact responded"""
        manager = ContactLifecycleManager()
        response_time = datetime(2024, 1, 15, 10, 30, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.set_last_response_at = AsyncMock(return_value={
                "contact_id": "contact-123",
                "last_response_at": response_time,
                "last_activity_date": response_time,
            })

            result = await manager.set_last_response_at(
                "user-123", "contact-123", response_time
            )

            assert result["last_response_at"] == response_time
            mock_dao.set_last_response_at.assert_called_once_with(
                "user-123", "contact-123", response_time
            )

    @pytest.mark.asyncio
    async def test_set_last_response_at_defaults_to_now(self):
        """Test that response_at defaults to now if not provided"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.set_last_response_at = AsyncMock(return_value={
                "contact_id": "contact-123",
                "last_response_at": datetime.utcnow(),
            })

            await manager.set_last_response_at("user-123", "contact-123")

            # Verify it was called with a datetime
            call_args = mock_dao.set_last_response_at.call_args
            assert call_args[0][0] == "user-123"
            assert call_args[0][1] == "contact-123"
            assert isinstance(call_args[0][2], datetime)

    @pytest.mark.asyncio
    async def test_set_last_response_at_not_tracked(self):
        """Test setting response for untracked contact returns None"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.set_last_response_at = AsyncMock(return_value=None)

            result = await manager.set_last_response_at(
                "user-123", "contact-123", datetime.utcnow()
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_set_last_response_at_empty_user_id(self):
        """Test with empty user ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.set_last_response_at("", "contact-123")

    @pytest.mark.asyncio
    async def test_set_last_response_at_empty_contact_id(self):
        """Test with empty contact ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.set_last_response_at("user-123", "")
