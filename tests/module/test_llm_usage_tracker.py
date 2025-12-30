"""Module tests for LLMUsageTracker"""
import pytest
import os
from unittest.mock import AsyncMock, patch
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_service_type():
    """Test that LLM tracker has correct service type"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        assert tracker.service_type == "openai"


@pytest.mark.asyncio
async def test_check_quota_available_success():
    """Test that check passes when tokens are available"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock the base class methods that call the DAO
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 10000, "request_count": 10, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 5000, "request_count": 5, "period": "day", "period_value": "2025-01-15"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should pass - plenty of tokens left
            result = await tracker.check_quota_available(1000, "test-user-id")
            assert result is True


@pytest.mark.asyncio
async def test_check_quota_global_limit_exceeded():
    """Test that check fails when global daily limit is exceeded"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - global usage at limit
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 99500, "request_count": 100, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 5000, "request_count": 5, "period": "day", "period_value": "2025-01-15"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should fail - global limit exceeded (need 1000, only 500 available)
            with pytest.raises(ValidationException, match="LLM token budget exhausted for organization"):
                await tracker.check_quota_available(1000, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_user_limit_exceeded():
    """Test that check fails when per-user daily quota is exceeded"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - user quota at limit
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 50000, "request_count": 50, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 19500, "request_count": 20, "period": "day", "period_value": "2025-01-15"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # Should fail - user quota exceeded (need 1000, only 500 available)
            with pytest.raises(ValidationException, match="Your daily LLM token quota exhausted"):
                await tracker.check_quota_available(1000, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_exactly_at_limit():
    """Test that check works correctly at exact boundary"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "10000", "LLM_PER_USER_DAILY_TOKENS": "5000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - exactly 100 tokens left globally
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 9900, "request_count": 99, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 4000, "request_count": 40, "period": "day", "period_value": "2025-01-15"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            # 100 tokens needed, 100 available - should pass
            result = await tracker.check_quota_available(100, "test-user-id")
            assert result is True

            # 101 tokens needed, 100 available - should fail
            with pytest.raises(ValidationException, match="LLM token budget exhausted"):
                await tracker.check_quota_available(101, "test-user-id")


@pytest.mark.asyncio
async def test_check_quota_warning_global():
    """Test that low token warning is logged for global usage"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - global usage at 95% (below 10% remaining)
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 95000, "request_count": 950, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 5000, "request_count": 50, "period": "day", "period_value": "2025-01-15"
        })

        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            with patch('melting.core.usage_tracking.llm_usage_tracker.app_logger') as mock_logger:
                await tracker.check_quota_available(100, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "Global LLM tokens running low" in call_args


@pytest.mark.asyncio
async def test_check_quota_warning_user():
    """Test that low token warning is logged for user quota"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - user quota at 85% (below 20% remaining)
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 50000, "request_count": 500, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 17000, "request_count": 170, "period": "day", "period_value": "2025-01-15"
        })

        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            with patch('melting.core.usage_tracking.llm_usage_tracker.app_logger') as mock_logger:
                await tracker.check_quota_available(100, "test-user-id")

                # Should log warning
                mock_logger.warning.assert_called()
                call_args = str(mock_logger.warning.call_args)
                assert "approaching daily LLM quota" in call_args


@pytest.mark.asyncio
async def test_track_usage():
    """Test recording token usage"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
            mock_dao.record_usage = AsyncMock()

            with patch('melting.core.usage_tracking.base_usage_tracker.app_logger') as mock_logger:
                await tracker.track_usage(
                    operation_type="chat_completion",
                    units_used=1500,
                    user_id="test-user-id",
                    resource_type="conversation",
                    resource_id="conv-123",
                    metadata={
                        "model": "gpt-4o-search-preview",
                        "prompt_tokens": 500,
                        "completion_tokens": 1000,
                        "total_tokens": 1500
                    }
                )

                # Verify DAO was called
                mock_dao.record_usage.assert_called_once()
                call_args = mock_dao.record_usage.call_args[0][0]
                assert call_args["operation_type"] == "chat_completion"
                assert call_args["units_used"] == 1500
                assert call_args["user_id"] == "test-user-id"
                assert call_args["service_type"] == "openai"
                assert call_args["resource_type"] == "conversation"
                assert call_args["request_metadata"]["model"] == "gpt-4o-search-preview"
                assert call_args["request_metadata"]["total_tokens"] == 1500

                # Verify logging
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_track_usage_minimal():
    """Test recording usage with minimal fields"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao:
            mock_dao.record_usage = AsyncMock()

            with patch('melting.core.usage_tracking.base_usage_tracker.app_logger'):
                await tracker.track_usage(
                    operation_type="domain_inference",
                    units_used=100,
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
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock the base class methods
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 60000, "request_count": 60, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 15000, "request_count": 15, "period": "day", "period_value": "2025-01-15"
        })

        result = await tracker.get_remaining_quota("test-user-id")

        assert result["global_remaining"] == 40000  # 100000 - 60000
        assert result["user_remaining"] == 5000     # 20000 - 15000
        assert result["global_limit"] == 100000
        assert result["user_limit"] == 20000
        assert result["global_used"] == 60000
        assert result["user_used"] == 15000
        assert result["period"] == "day"


@pytest.mark.asyncio
async def test_get_remaining_quota_zero_usage():
    """Test getting remaining quota with zero usage"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Mock - no usage yet
        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "day", "period_value": "2025-01-15"
        })

        result = await tracker.get_remaining_quota("test-user-id")

        assert result["global_remaining"] == 100000
        assert result["user_remaining"] == 20000
        assert result["global_used"] == 0
        assert result["user_used"] == 0


@pytest.mark.asyncio
async def test_next_reset_time():
    """Test calculating next daily reset time"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Get reset time
        reset_time = tracker._next_reset_time()

        # Should be in format "YYYY-MM-DD HH:MM UTC"
        assert isinstance(reset_time, str)
        assert "UTC" in reset_time
        assert "00:00" in reset_time  # Midnight


@pytest.mark.asyncio
async def test_default_values_when_env_not_set():
    """Test that tracker uses default values when env vars not set"""
    # Clear env vars
    with patch.dict(os.environ, {}, clear=True):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        # Should use defaults
        assert tracker.daily_limit == 50000000
        assert tracker.per_user_daily == 500000


@pytest.mark.asyncio
async def test_singleton_instance():
    """Test that singleton instance is properly exported"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker

        assert llm_usage_tracker is not None
        assert llm_usage_tracker.service_type == "openai"


@pytest.mark.asyncio
async def test_inherits_from_base_usage_tracker():
    """Test that LLMUsageTracker inherits from BaseUsageTracker"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        from melting.core.usage_tracking.base_usage_tracker import BaseUsageTracker

        assert issubclass(LLMUsageTracker, BaseUsageTracker)

        tracker = LLMUsageTracker()
        assert isinstance(tracker, BaseUsageTracker)


@pytest.mark.asyncio
async def test_uses_day_period_not_month():
    """Test that LLM tracker queries daily usage, not monthly"""
    with patch.dict(os.environ, {"LLM_DAILY_TOKENS": "100000", "LLM_PER_USER_DAILY_TOKENS": "20000"}):
        from melting.core.usage_tracking.llm_usage_tracker import LLMUsageTracker
        tracker = LLMUsageTracker()

        tracker.get_total_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "day", "period_value": "2025-01-15"
        })
        tracker.get_user_usage = AsyncMock(return_value={
            "units_used": 0, "request_count": 0, "period": "day", "period_value": "2025-01-15"
        })

        # Mock users_dao.get_by_id to return non-admin user
        with patch('melting.core.dao.users_dao.users_dao') as mock_users_dao:
            mock_users_dao.get_by_id = AsyncMock(return_value=None)

            await tracker.check_quota_available(100, "test-user-id")

            # Verify 'day' period was used
            tracker.get_total_usage.assert_called_once_with(period='day')
            tracker.get_user_usage.assert_called_once_with("test-user-id", period='day')
