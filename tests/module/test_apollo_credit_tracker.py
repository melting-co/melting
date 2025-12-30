"""Module tests for ApolloUsageTracker"""
import pytest
import os
from unittest.mock import AsyncMock, patch
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_check_quota_available_success():
    """Test that check passes when credits are available"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock the base class methods that call the DAO
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 100, "request_count": 10, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 50, "request_count": 5, "period": "month", "period_value": "2025-01"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should pass - plenty of credits left
            result = await tracker.check_quota_available(10, "test-user-id")
            assert result is True


@pytest.mark.asyncio
async def test_check_quota_global_limit_exceeded():
    """Test that check fails when global limit is exceeded"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - global usage at limit
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 995, "request_count": 995, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 50, "request_count": 50, "period": "month", "period_value": "2025-01"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should fail - global limit exceeded
            with pytest.raises(ValidationException, match="Apollo credits exhausted for organization"):
                await tracker.check_quota_available(10, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_user_limit_exceeded():
    """Test that check fails when per-user quota is exceeded"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - user quota at limit
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 500, "request_count": 500, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 195, "request_count": 195, "period": "month", "period_value": "2025-01"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should fail - user quota exceeded
            with pytest.raises(ValidationException, match="Your Apollo credit quota exhausted"):
                await tracker.check_quota_available(10, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_exactly_at_limit():
    """Test that check fails when trying to exceed limit by exactly 1"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "100", "APOLLO_PER_USER_CREDITS": "50"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - exactly 1 credit left
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 99, "request_count": 99, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 40, "request_count": 40, "period": "month", "period_value": "2025-01"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # 1 credit needed, 1 available - should pass
            result = await tracker.check_quota_available(1, "test-user-id")
            assert result is True

            # 2 credits needed, 1 available - should fail
            with pytest.raises(ValidationException, match="Apollo credits exhausted"):
                await tracker.check_quota_available(2, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_warning_global():
    """Test that low credit warning is logged for global usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - global usage at 95% (below 10% remaining)
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 950, "request_count": 950, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 50, "request_count": 50, "period": "month", "period_value": "2025-01"
        })

        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            with patch('melting.core.usage_tracking.apollo_usage_tracker.app_logger') as mock_logger:
                await tracker.check_quota_available(5, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "Global Apollo credits running low" in call_args


@pytest.mark.asyncio
async def test_check_quota_warning_user():
    """Test that low credit warning is logged for user quota"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - user quota at 85% (below 20% remaining)
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 500, "request_count": 500, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 170, "request_count": 170, "period": "month", "period_value": "2025-01"
        })

        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            with patch('melting.core.usage_tracking.apollo_usage_tracker.app_logger') as mock_logger:
                await tracker.check_quota_available(5, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "approaching quota" in call_args


@pytest.mark.asyncio
async def test_track_usage():
    """Test recording credit usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
            mock_dao.record_usage = AsyncMock()

            with patch('melting.core.usage_tracking.base_usage_tracker.app_logger') as mock_logger:
                await tracker.track_usage(
                    operation_type="enrich_organization",
                    units_used=1,
                    user_id="test-user-id",
                    resource_type="company",
                    resource_id="company-id",
                    metadata={"domain": "example.com"}
                )

                # Verify DAO was called
                mock_dao.record_usage.assert_called_once()
                call_args = mock_dao.record_usage.call_args[0][0]
                assert call_args["operation_type"] == "enrich_organization"
                assert call_args["units_used"] == 1
                assert call_args["user_id"] == "test-user-id"
                assert call_args["service_type"] == "apollo"
                assert call_args["resource_type"] == "company"
                assert call_args["resource_id"] == "company-id"
                assert call_args["request_metadata"]["domain"] == "example.com"

                # Verify logging
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_track_usage_minimal():
    """Test recording usage with minimal fields"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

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
async def test_get_remaining_quota():
    """Test getting remaining quota for user"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock the base class methods
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 600, "request_count": 60, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 150, "request_count": 15, "period": "month", "period_value": "2025-01"
        })

        result = await tracker.get_remaining_quota("test-user-id")

        assert result["global_remaining"] == 400  # 1000 - 600
        assert result["user_remaining"] == 50     # 200 - 150
        assert result["global_limit"] == 1000
        assert result["user_limit"] == 200
        assert result["global_used"] == 600
        assert result["user_used"] == 150
        assert result["period"] == "month"


@pytest.mark.asyncio
async def test_get_remaining_quota_zero_usage():
    """Test getting remaining quota with zero usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - no usage yet
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "month", "period_value": "2025-01"
        })

        result = await tracker.get_remaining_quota("test-user-id")

        assert result["global_remaining"] == 1000
        assert result["user_remaining"] == 200
        assert result["global_used"] == 0
        assert result["user_used"] == 0


@pytest.mark.asyncio
async def test_next_reset_date():
    """Test calculating next credit reset date"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Get reset date
        reset_date = tracker._next_reset_date()

        # Should be first day of next month in YYYY-MM-DD format
        assert isinstance(reset_date, str)
        assert len(reset_date) == 10  # YYYY-MM-DD
        assert reset_date.count("-") == 2

        # Parse and verify it's in the future
        from datetime import datetime
        reset_datetime = datetime.strptime(reset_date, "%Y-%m-%d")
        now = datetime.now()
        assert reset_datetime > now


@pytest.mark.asyncio
async def test_next_reset_date_december():
    """Test reset date calculation for December (edge case)"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        from datetime import datetime as real_datetime
        tracker = ApolloUsageTracker()

        # Mock current date as December
        mock_december = real_datetime(2024, 12, 15)

        with patch('melting.core.usage_tracking.apollo_usage_tracker.datetime') as mock_datetime:
            # Preserve the datetime class while mocking now()
            mock_datetime.now.return_value = mock_december
            mock_datetime.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

            reset_date = tracker._next_reset_date()

            # Should be January 1st of next year
            assert reset_date == "2025-01-01"


@pytest.mark.asyncio
async def test_check_quota_with_bulk_operation():
    """Test checking quota for bulk operations (multiple credits needed)"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.usage_tracking.apollo_usage_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock - 190 user credits used, 10 remaining
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 500, "request_count": 500, "period": "month", "period_value": "2025-01"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 190, "request_count": 190, "period": "month", "period_value": "2025-01"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Bulk operation needing 5 credits - should pass
            result = await tracker.check_quota_available(5, "test-user-id")
            assert result is True

            # Bulk operation needing 15 credits - should fail (user quota)
            with pytest.raises(ValidationException, match="Your Apollo credit quota exhausted"):
                await tracker.check_quota_available(15, "test-user-id")
