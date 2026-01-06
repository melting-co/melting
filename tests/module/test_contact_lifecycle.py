"""Module tests for ContactLifecycleManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.outreach.contact_lifecycle import ContactLifecycleManager
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


class TestContactLifecycleManagerRecordOutreach:
    """Test record_outreach functionality"""

    @pytest.mark.asyncio
    async def test_record_outreach_success(self):
        """Test recording outreach sent"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_contact_tracking = AsyncMock(return_value={
                "status": "waiting_for_response",
            })

            result = await manager.record_outreach("user-123", "contact-123")

            assert result["status"] == "waiting_for_response"


class TestContactLifecycleManagerGetContactsToMonitor:
    """Test get_contacts_to_monitor functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_to_monitor(self):
        """Test getting contacts to monitor for responses"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_tracked_contacts_by_statuses = AsyncMock(side_effect=[
                [{"contact_id": "c1", "status": "waiting_for_response"}],
                [{"contact_id": "c2", "status": "needs_reply"}],
            ])

            result = await manager.get_contacts_to_monitor("user-123")

            assert len(result["waiting"]) == 1
            assert len(result["needs_reply"]) == 1

    @pytest.mark.asyncio
    async def test_get_contacts_to_monitor_empty_user_id(self):
        """Test getting contacts to monitor with empty user ID"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_to_monitor("")


class TestContactLifecycleManagerMarkResponded:
    """Test mark_responded functionality"""

    @pytest.mark.asyncio
    async def test_mark_responded_success(self):
        """Test marking contact as responded"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock()
            mock_dao.update_last_activity_date = AsyncMock()
            mock_dao.reset_followup_count = AsyncMock()

            result = await manager.mark_responded("user-123", "contact-123")

            assert result == "needs_reply"
            mock_dao.reset_followup_count.assert_called_once()


class TestContactLifecycleManagerMarkDeadLead:
    """Test mark_dead_lead functionality"""

    @pytest.mark.asyncio
    async def test_mark_dead_lead_success(self):
        """Test marking contact as dead lead"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock(return_value={
                "status": "dead_lead"
            })

            result = await manager.mark_dead_lead("user-123", "contact-123")

            assert result["status"] == "dead_lead"

    @pytest.mark.asyncio
    async def test_mark_dead_lead_not_found(self):
        """Test marking non-tracked contact as dead lead"""
        manager = ContactLifecycleManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
                await manager.mark_dead_lead("user-123", "nonexistent")


class TestContactLifecycleManagerContactsNeedingFollowup:
    """Test get_contacts_needing_followup functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_success(self):
        """Test getting contacts that need follow-up"""
        manager = ContactLifecycleManager()
        # Contact with last activity 5 business days ago (needs followup)
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 1,
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5  # 5 business days since last activity

            result = await manager.get_contacts_needing_followup("user-123")

            assert len(result) == 1
            assert result[0]["id"] == "contact-1"
            assert result[0]["days_since_activity"] == 5

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_excludes_max_attempts(self):
        """Test that contacts with max followup attempts are excluded"""
        manager = ContactLifecycleManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 3,  # Max attempts reached
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5

            result = await manager.get_contacts_needing_followup("user-123")

            assert len(result) == 0  # Excluded due to max attempts

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_excludes_recent(self):
        """Test that contacts with recent activity are excluded"""
        manager = ContactLifecycleManager()
        recent_activity = datetime.now()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": recent_activity,
                    "followup_count": 0,
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 1  # Only 1 business day

            result = await manager.get_contacts_needing_followup("user-123")

            assert len(result) == 0  # Excluded due to recent activity

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_empty_user_id(self):
        """Test with empty user ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_needing_followup("")


class TestContactLifecycleManagerContactsForDeadLead:
    """Test get_contacts_for_dead_lead functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_success(self):
        """Test getting contacts that should be marked as dead leads"""
        manager = ContactLifecycleManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 3,  # Max attempts reached
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5  # Threshold met

            result = await manager.get_contacts_for_dead_lead("user-123")

            assert len(result) == 1
            assert result[0]["id"] == "contact-1"
            assert result[0]["days_since_activity"] == 5

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_excludes_under_max_attempts(self):
        """Test contacts under max followup attempts are excluded"""
        manager = ContactLifecycleManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 2,  # Under max
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5

            result = await manager.get_contacts_for_dead_lead("user-123")

            assert len(result) == 0

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_empty_user_id(self):
        """Test with empty user ID raises ValidationException"""
        manager = ContactLifecycleManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_for_dead_lead("")
