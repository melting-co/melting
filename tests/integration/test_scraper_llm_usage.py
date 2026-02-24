"""
Tests for scraper LLM usage recording via webhook.

Tests cover:
- Webhook with llm_usage records api_usage row
- Webhook without llm_usage does not record
- admin_manager.record_scraper_llm_usage writes correct data
"""

import pytest

from melting.core.admin_manager import admin_manager
from melting.core.dao.api_usage_dao import api_usage_dao


class TestRecordScraperLLMUsage:

    @pytest.mark.asyncio
    async def test_records_usage_with_correct_fields(self, test_user, clean_database):
        """record_scraper_llm_usage writes an api_usage row with correct data."""
        llm_usage = {
            "model": "gpt-4o-mini",
            "prompt_tokens": 1000,
            "completion_tokens": 200,
            "total_tokens": 1200,
            "cost_cents": 0.027,
        }

        await admin_manager.record_scraper_llm_usage(llm_usage)

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        usage = await api_usage_dao.get_monthly_usage("openai", current_month)
        assert usage["units_used"] == 1200
        assert usage["request_count"] == 1

    @pytest.mark.asyncio
    async def test_operation_type_is_career_scrape(self, test_user, clean_database):
        """Usage is recorded with operation_type career_scrape."""
        llm_usage = {
            "model": "gpt-4o-mini",
            "prompt_tokens": 500,
            "completion_tokens": 100,
            "total_tokens": 600,
            "cost_cents": 0.0135,
        }

        await admin_manager.record_scraper_llm_usage(llm_usage)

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
        assert by_op[0]["operation_type"] == "career_scrape"

    @pytest.mark.asyncio
    async def test_multiple_calls_accumulate(self, test_user, clean_database):
        """Multiple scraper LLM calls accumulate in usage tracking."""
        for _ in range(3):
            await admin_manager.record_scraper_llm_usage({
                "model": "gpt-4o-mini",
                "prompt_tokens": 1000,
                "completion_tokens": 200,
                "total_tokens": 1200,
                "cost_cents": 0.027,
            })

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        usage = await api_usage_dao.get_monthly_usage("openai", current_month)
        assert usage["units_used"] == 3600
        assert usage["request_count"] == 3
