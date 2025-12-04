"""Module tests for GmailUsageTracker"""
import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_service_type():
    """Test that Gmail tracker has correct service type"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    assert tracker.service_type == "gmail"


@pytest.mark.asyncio
async def test_check_quota_available_always_true():
    """Test that check_quota_available always returns True (no quota)"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    # Gmail has no quota - should always return True
    result = await tracker.check_quota_available(1, "test-user-id")
    assert result is True

    # Even for large values
    result = await tracker.check_quota_available(1000000, "test-user-id")
    assert result is True


@pytest.mark.asyncio
async def test_get_remaining_quota_returns_none():
    """Test that get_remaining_quota returns None (unlimited)"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    # Gmail has no quota - should return None
    result = await tracker.get_remaining_quota("test-user-id")
    assert result is None


@pytest.mark.asyncio
async def test_track_usage_send_email():
    """Test tracking send_email operation"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.record_usage = AsyncMock()

        with patch('melting.core.usage_tracking.base_usage_tracker.app_logger') as mock_logger:
            await tracker.track_usage(
                operation_type="send_email",
                units_used=1,
                user_id="test-user-id",
                resource_type="email",
                resource_id="gmail-msg-123",
                metadata={"to_email": "recipient@example.com", "contact_id": "contact-123"}
            )

            # Verify DAO was called with correct data
            mock_dao.record_usage.assert_called_once()
            call_args = mock_dao.record_usage.call_args[0][0]
            assert call_args["operation_type"] == "send_email"
            assert call_args["units_used"] == 1
            assert call_args["user_id"] == "test-user-id"
            assert call_args["service_type"] == "gmail"
            assert call_args["resource_type"] == "email"
            assert call_args["resource_id"] == "gmail-msg-123"
            assert call_args["request_metadata"]["to_email"] == "recipient@example.com"

            # Verify logging
            mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_track_usage_list_messages():
    """Test tracking list_messages operation"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.record_usage = AsyncMock()

        with patch('melting.core.usage_tracking.base_usage_tracker.app_logger'):
            await tracker.track_usage(
                operation_type="list_messages",
                units_used=1,
                user_id="test-user-id",
                resource_type="email",
                metadata={"query": "from:test@example.com", "max_results": 100, "results_count": 5}
            )

            # Verify DAO was called
            call_args = mock_dao.record_usage.call_args[0][0]
            assert call_args["operation_type"] == "list_messages"
            assert call_args["service_type"] == "gmail"
            assert call_args["request_metadata"]["query"] == "from:test@example.com"
            assert call_args["request_metadata"]["results_count"] == 5


@pytest.mark.asyncio
async def test_track_usage_get_message():
    """Test tracking get_message operation"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.record_usage = AsyncMock()

        with patch('melting.core.usage_tracking.base_usage_tracker.app_logger'):
            await tracker.track_usage(
                operation_type="get_message",
                units_used=1,
                user_id="test-user-id",
                resource_type="email",
                resource_id="gmail-msg-456"
            )

            # Verify DAO was called
            call_args = mock_dao.record_usage.call_args[0][0]
            assert call_args["operation_type"] == "get_message"
            assert call_args["service_type"] == "gmail"
            assert call_args["resource_id"] == "gmail-msg-456"


@pytest.mark.asyncio
async def test_track_usage_minimal():
    """Test tracking with minimal fields"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.record_usage = AsyncMock()

        with patch('melting.core.usage_tracking.base_usage_tracker.app_logger'):
            await tracker.track_usage(
                operation_type="test_operation",
                units_used=1,
                user_id="test-user-id"
            )

            # Verify DAO was called with None for optional fields
            call_args = mock_dao.record_usage.call_args[0][0]
            assert call_args["resource_type"] is None
            assert call_args["resource_id"] is None
            assert call_args["request_metadata"] == {}


@pytest.mark.asyncio
async def test_get_user_usage():
    """Test getting user usage stats"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.get_user_monthly_usage = AsyncMock(return_value={
            "units_used": 25,
            "request_count": 25
        })

        result = await tracker.get_user_usage("test-user-id", period="month")

        assert result["units_used"] == 25
        assert result["request_count"] == 25
        assert result["period"] == "month"

        # Verify DAO was called with correct service type
        mock_dao.get_user_monthly_usage.assert_called_once()
        call_args = mock_dao.get_user_monthly_usage.call_args
        assert call_args[0][1] == "gmail"  # service_type


@pytest.mark.asyncio
async def test_get_total_usage():
    """Test getting total usage across all users"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    tracker = GmailUsageTracker()

    with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
        mock_dao.get_monthly_usage = AsyncMock(return_value={
            "units_used": 500,
            "request_count": 500
        })

        result = await tracker.get_total_usage(period="month")

        assert result["units_used"] == 500
        assert result["request_count"] == 500
        assert result["period"] == "month"


@pytest.mark.asyncio
async def test_singleton_instance():
    """Test that singleton instance is properly exported"""
    from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker

    assert gmail_usage_tracker is not None
    assert gmail_usage_tracker.service_type == "gmail"


@pytest.mark.asyncio
async def test_inherits_from_base_usage_tracker():
    """Test that GmailUsageTracker inherits from BaseUsageTracker"""
    from melting.core.usage_tracking.gmail_usage_tracker import GmailUsageTracker
    from melting.core.usage_tracking.base_usage_tracker import BaseUsageTracker

    assert issubclass(GmailUsageTracker, BaseUsageTracker)

    tracker = GmailUsageTracker()
    assert isinstance(tracker, BaseUsageTracker)
