"""Module tests for ApolloUsageTracker"""
import pytest
import os
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_check_credits_available_success():
    """Test that check passes when credits are available"""
    # Set env vars for test
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO responses - low usage
        mock_global_usage = {"credits_used": 100, "request_count": 10}
        mock_user_usage = {"credits_used": 50, "request_count": 5}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            # Should pass - plenty of credits left
            result = await tracker.check_credits_available(10, "test-user-id")
            assert result is True


@pytest.mark.asyncio
async def test_check_credits_global_limit_exceeded():
    """Test that check fails when global limit is exceeded"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - global usage at limit
        mock_global_usage = {"credits_used": 995, "request_count": 995}
        mock_user_usage = {"credits_used": 50, "request_count": 50}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            # Should fail - global limit exceeded
            with pytest.raises(ValidationException, match="Apollo credits exhausted for organization"):
                await tracker.check_credits_available(10, "test-user-id")


@pytest.mark.asyncio
async def test_check_credits_user_quota_exceeded():
    """Test that check fails when per-user quota is exceeded"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - user quota at limit
        mock_global_usage = {"credits_used": 500, "request_count": 500}
        mock_user_usage = {"credits_used": 195, "request_count": 195}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            # Should fail - user quota exceeded
            with pytest.raises(ValidationException, match="Your Apollo credit quota exhausted"):
                await tracker.check_credits_available(10, "test-user-id")


@pytest.mark.asyncio
async def test_check_credits_exactly_at_limit():
    """Test that check fails when trying to exceed limit by exactly 1"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "100", "APOLLO_PER_USER_CREDITS": "50"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - exactly 1 credit left
        mock_global_usage = {"credits_used": 99, "request_count": 99}
        mock_user_usage = {"credits_used": 40, "request_count": 40}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            # 1 credit needed, 1 available - should pass
            result = await tracker.check_credits_available(1, "test-user-id")
            assert result is True

            # 2 credits needed, 1 available - should fail
            with pytest.raises(ValidationException, match="Apollo credits exhausted"):
                await tracker.check_credits_available(2, "test-user-id")


@pytest.mark.asyncio
async def test_check_credits_warning_global():
    """Test that low credit warning is logged for global usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - global usage at 95% (below 10% remaining)
        mock_global_usage = {"credits_used": 950, "request_count": 950}
        mock_user_usage = {"credits_used": 50, "request_count": 50}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            with patch('melting.core.apollo_credit_tracker.app_logger') as mock_logger:
                await tracker.check_credits_available(5, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "Global Apollo credits running low" in call_args


@pytest.mark.asyncio
async def test_check_credits_warning_user():
    """Test that low credit warning is logged for user quota"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - user quota at 85% (below 20% remaining)
        mock_global_usage = {"credits_used": 500, "request_count": 500}
        mock_user_usage = {"credits_used": 170, "request_count": 170}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            with patch('melting.core.apollo_credit_tracker.app_logger') as mock_logger:
                await tracker.check_credits_available(5, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "approaching quota" in call_args


@pytest.mark.asyncio
async def test_track_usage():
    """Test recording credit usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.record_usage = AsyncMock()

            with patch('melting.core.apollo_credit_tracker.app_logger') as mock_logger:
                await tracker.track_usage(
                    operation_type="enrich_organization",
                    credits_used=1,
                    user_id="test-user-id",
                    resource_type="company",
                    resource_id="company-id",
                    metadata={"domain": "example.com"}
                )

                # Verify DAO was called
                mock_dao.record_usage.assert_called_once()
                call_args = mock_dao.record_usage.call_args[0][0]
                assert call_args["operation_type"] == "enrich_organization"
                assert call_args["credits_used"] == 1
                assert call_args["user_id"] == "test-user-id"
                assert call_args["resource_type"] == "company"
                assert call_args["resource_id"] == "company-id"
                assert call_args["request_metadata"]["domain"] == "example.com"

                # Verify logging
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_track_usage_minimal():
    """Test recording usage with minimal fields"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.record_usage = AsyncMock()

            with patch('melting.core.apollo_credit_tracker.app_logger'):
                await tracker.track_usage(
                    operation_type="test_operation",
                    credits_used=1,
                    user_id="test-user-id"
                )

                # Verify DAO was called with None for optional fields
                call_args = mock_dao.record_usage.call_args[0][0]
                assert call_args["resource_type"] is None
                assert call_args["resource_id"] is None
                assert call_args["request_metadata"] == {}


@pytest.mark.asyncio
async def test_get_remaining_credits():
    """Test getting remaining credits for user"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO responses
        mock_global_usage = {"credits_used": 600, "request_count": 60}
        mock_user_usage = {"credits_used": 150, "request_count": 15}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            result = await tracker.get_remaining_credits("test-user-id")

            assert result["global_remaining"] == 400  # 1000 - 600
            assert result["user_remaining"] == 50     # 200 - 150
            assert result["global_limit"] == 1000
            assert result["user_quota"] == 200
            assert result["global_used"] == 600
            assert result["user_used"] == 150


@pytest.mark.asyncio
async def test_get_remaining_credits_zero_usage():
    """Test getting remaining credits with zero usage"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - no usage yet
        mock_global_usage = {"credits_used": 0, "request_count": 0}
        mock_user_usage = {"credits_used": 0, "request_count": 0}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            result = await tracker.get_remaining_credits("test-user-id")

            assert result["global_remaining"] == 1000
            assert result["user_remaining"] == 200
            assert result["global_used"] == 0
            assert result["user_used"] == 0


@pytest.mark.asyncio
async def test_next_reset_date():
    """Test calculating next credit reset date"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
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
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        from datetime import datetime as real_datetime
        tracker = ApolloUsageTracker()

        # Mock current date as December
        mock_december = real_datetime(2024, 12, 15)

        with patch('melting.core.apollo_credit_tracker.datetime') as mock_datetime:
            # Preserve the datetime class while mocking now()
            mock_datetime.now.return_value = mock_december
            mock_datetime.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

            reset_date = tracker._next_reset_date()

            # Should be January 1st of next year
            assert reset_date == "2025-01-01"


@pytest.mark.asyncio
async def test_check_credits_with_bulk_operation():
    """Test checking credits for bulk operations (multiple credits needed)"""
    with patch.dict(os.environ, {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"}):
        from melting.core.apollo_credit_tracker import ApolloUsageTracker
        tracker = ApolloUsageTracker()

        # Mock DAO - 190 user credits used, 10 remaining
        mock_global_usage = {"credits_used": 500, "request_count": 500}
        mock_user_usage = {"credits_used": 190, "request_count": 190}

        with patch('melting.core.dao.apollo_usage_dao.apollo_usage_dao') as mock_dao:
            mock_dao.get_monthly_usage = AsyncMock(return_value=mock_global_usage)
            mock_dao.get_user_monthly_usage = AsyncMock(return_value=mock_user_usage)

            # Bulk operation needing 5 credits - should pass
            result = await tracker.check_credits_available(5, "test-user-id")
            assert result is True

            # Bulk operation needing 15 credits - should fail (user quota)
            with pytest.raises(ValidationException, match="Your Apollo credit quota exhausted"):
                await tracker.check_credits_available(15, "test-user-id")
