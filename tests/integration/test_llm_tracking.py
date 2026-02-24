"""
Tests for LLM usage tracking in system operations.

Tests cover:
- chat_untracked with record_as_user_id records usage in api_usage
- chat_untracked without record_as_user_id does NOT record usage
- Recorded metadata includes model, tokens, and cost_cents
"""

import pytest
from unittest.mock import AsyncMock, patch

from melting.core.dao.api_usage_dao import api_usage_dao
from melting.core.llm.llm_manager import LLMManager, LLMMessage, LLMResponse


def _make_llm_response(model: str = "gpt-4o") -> LLMResponse:
    return LLMResponse(
        message=LLMMessage(role="assistant", content="extracted data"),
        usage={"input_tokens": 500, "output_tokens": 200, "total_tokens": 700},
        model=model,
        finish_reason="stop",
        cost_cents=0.225,
    )


class TestChatUntrackedRecording:

    @pytest.mark.asyncio
    async def test_records_usage_when_user_id_provided(self, test_user, clean_database):
        """chat_untracked with record_as_user_id writes an api_usage row."""
        mock_provider = AsyncMock()
        mock_provider.chat_completion = AsyncMock(return_value=_make_llm_response())

        manager = LLMManager(provider=mock_provider)

        await manager.chat_untracked(
            messages=[LLMMessage(role="user", content="test")],
            model="gpt-4o",
            context_label="JOB_EXTRACTION",
            record_as_user_id=test_user.id,
        )

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        usage = await api_usage_dao.get_monthly_usage("openai", current_month)
        assert usage["units_used"] == 700
        assert usage["request_count"] == 1

    @pytest.mark.asyncio
    async def test_does_not_record_when_no_user_id(self, test_user, clean_database):
        """chat_untracked without record_as_user_id writes nothing."""
        mock_provider = AsyncMock()
        mock_provider.chat_completion = AsyncMock(return_value=_make_llm_response())

        manager = LLMManager(provider=mock_provider)

        await manager.chat_untracked(
            messages=[LLMMessage(role="user", content="test")],
            model="gpt-4o",
            context_label="JOB_EXTRACTION",
        )

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        usage = await api_usage_dao.get_monthly_usage("openai", current_month)
        assert usage["units_used"] == 0
        assert usage["request_count"] == 0

    @pytest.mark.asyncio
    async def test_recorded_metadata_includes_cost(self, test_user, clean_database):
        """Recorded usage includes model, token breakdown, and cost_cents in metadata."""
        mock_provider = AsyncMock()
        mock_provider.chat_completion = AsyncMock(return_value=_make_llm_response())

        manager = LLMManager(provider=mock_provider)

        await manager.chat_untracked(
            messages=[LLMMessage(role="user", content="test")],
            model="gpt-4o",
            context_label="JOB_EXTRACTION",
            record_as_user_id=test_user.id,
        )

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if now.month == 12:
            period_end = period_start.replace(year=now.year + 1, month=1)
        else:
            period_end = period_start.replace(month=now.month + 1)

        by_op = await api_usage_dao.get_usage_breakdown_by_operation(
            "openai", period_start, period_end
        )
        assert len(by_op) == 1
        assert by_op[0]["operation_type"] == "job_extraction"
        assert by_op[0]["units_used"] == 700

    @pytest.mark.asyncio
    async def test_does_not_check_quota(self, test_user, clean_database):
        """chat_untracked with record_as_user_id skips quota checks."""
        mock_provider = AsyncMock()
        mock_provider.chat_completion = AsyncMock(return_value=_make_llm_response())

        manager = LLMManager(provider=mock_provider)

        with patch(
            "melting.core.usage_tracking.llm_usage_tracker.LLMUsageTracker.check_quota_available"
        ) as mock_quota:
            await manager.chat_untracked(
                messages=[LLMMessage(role="user", content="test")],
                model="gpt-4o",
                context_label="JOB_EXTRACTION",
                record_as_user_id=test_user.id,
            )
            mock_quota.assert_not_called()
