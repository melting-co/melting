"""
Tests for Apollo credit stats in admin_manager.py

Tests cover:
- get_apollo_credit_stats() returns correct shape
- Zero usage returns zeros
- Percentage calculation is correct
- Breakdown by operation and user are included
"""

import os
import pytest

from melting.core.dao.api_usage_dao import api_usage_dao


@pytest.fixture(autouse=True)
def set_apollo_credits_env():
    prev = os.environ.get("APOLLO_MONTHLY_CREDITS")
    os.environ["APOLLO_MONTHLY_CREDITS"] = "5040"
    yield
    if prev is None:
        del os.environ["APOLLO_MONTHLY_CREDITS"]
    else:
        os.environ["APOLLO_MONTHLY_CREDITS"] = prev


class TestGetApolloCreditStats:
    """Tests for get_apollo_credit_stats()."""

    @pytest.mark.asyncio
    async def test_returns_correct_shape(self, test_user, clean_database):
        """Stats response contains all expected fields."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_apollo_credit_stats()

        assert "credits_used" in result
        assert "credits_limit" in result
        assert "credits_remaining" in result
        assert "percent_used" in result
        assert "period" in result
        assert "by_operation" in result
        assert "by_user" in result

    @pytest.mark.asyncio
    async def test_zero_usage(self, test_user, clean_database):
        """With no usage data, credits_used is 0 and remaining equals limit."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_apollo_credit_stats()

        assert result["credits_used"] == 0
        assert result["credits_remaining"] == result["credits_limit"]
        assert result["percent_used"] == 0.0
        assert result["by_operation"] == []
        assert result["by_user"] == []

    @pytest.mark.asyncio
    async def test_with_usage_data(self, test_user, clean_database):
        """Credits used reflects actual api_usage records."""
        from melting.core.admin_manager import admin_manager

        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 10,
        })
        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 5,
        })
        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "get_job_postings",
            "units_used": 20,
        })

        result = await admin_manager.get_apollo_credit_stats()

        assert result["credits_used"] == 35
        assert result["credits_remaining"] == result["credits_limit"] - 35

    @pytest.mark.asyncio
    async def test_percentage_calculation(self, test_user, clean_database):
        """Percent used is calculated correctly and rounded to 1 decimal."""
        from melting.core.admin_manager import admin_manager

        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 100,
        })

        result = await admin_manager.get_apollo_credit_stats()

        expected_pct = round(100 / result["credits_limit"] * 100, 1)
        assert result["percent_used"] == expected_pct

    @pytest.mark.asyncio
    async def test_operation_breakdown(self, test_user, clean_database):
        """by_operation groups usage by operation_type."""
        from melting.core.admin_manager import admin_manager

        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 10,
        })
        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "get_job_postings",
            "units_used": 20,
        })

        result = await admin_manager.get_apollo_credit_stats()

        ops = result["by_operation"]
        assert len(ops) == 2

        # Should be sorted by units_used DESC
        assert ops[0]["operation_type"] == "get_job_postings"
        assert ops[0]["units_used"] == 20
        assert ops[1]["operation_type"] == "enrich_person"
        assert ops[1]["units_used"] == 10

    @pytest.mark.asyncio
    async def test_user_breakdown(self, test_user, second_user, clean_database):
        """by_user groups usage by user with email."""
        from melting.core.admin_manager import admin_manager

        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 50,
        })
        await api_usage_dao.record_usage({
            "user_id": second_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 30,
        })

        result = await admin_manager.get_apollo_credit_stats()

        users = result["by_user"]
        assert len(users) == 2

        # Sorted by units_used DESC — test_user used more
        assert users[0]["units_used"] == 50
        assert users[0]["username"] == test_user.email
        assert users[1]["units_used"] == 30
        assert users[1]["username"] == second_user.email

    @pytest.mark.asyncio
    async def test_ignores_non_apollo_usage(self, test_user, clean_database):
        """Only apollo service_type is counted."""
        from melting.core.admin_manager import admin_manager

        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 10,
        })
        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "openai",
            "operation_type": "chat_completion",
            "units_used": 5000,
        })

        result = await admin_manager.get_apollo_credit_stats()

        assert result["credits_used"] == 10

    @pytest.mark.asyncio
    async def test_period_is_current_month(self, test_user, clean_database):
        """Period string matches current YYYY-MM."""
        from melting.core.admin_manager import admin_manager
        from datetime import datetime, timezone

        result = await admin_manager.get_apollo_credit_stats()

        now = datetime.now(timezone.utc)
        expected_period = now.strftime("%Y-%m")
        assert result["period"] == expected_period

    @pytest.mark.asyncio
    async def test_credits_limit_from_env(self, test_user, clean_database):
        """Credits limit reads from APOLLO_MONTHLY_CREDITS env var."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_apollo_credit_stats()

        expected_limit = int(os.environ["APOLLO_MONTHLY_CREDITS"])
        assert result["credits_limit"] == expected_limit
