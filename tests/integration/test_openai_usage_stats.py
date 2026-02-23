"""
Tests for OpenAI usage stats: DAO cost queries, admin manager, and API route.

Tests cover:
- get_monthly_cost sums cost_cents from JSONB
- get_openai_usage_stats returns correct shape with budget
- Cost breakdown by operation and user
- Zero usage returns zeros
- Route auth (admin 200, non-admin 403, unauth 401)
"""

import os
import pytest
import jwt
from datetime import datetime, timezone, timedelta

from melting.core.dao.api_usage_dao import api_usage_dao
from melting.core.auth.auth_config import get_jwt_secret


@pytest.fixture(autouse=True)
def set_openai_budget_env():
    prev = os.environ.get("OPENAI_MONTHLY_BUDGET_CENTS")
    os.environ["OPENAI_MONTHLY_BUDGET_CENTS"] = "5000"
    yield
    if prev is None:
        os.environ.pop("OPENAI_MONTHLY_BUDGET_CENTS", None)
    else:
        os.environ["OPENAI_MONTHLY_BUDGET_CENTS"] = prev


def _make_jwt(user_id: str, email: str, is_admin: bool) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": is_admin,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


async def _record_openai_usage(user_id, operation, tokens, cost_cents, model="gpt-4o"):
    await api_usage_dao.record_usage({
        "user_id": user_id,
        "service_type": "openai",
        "operation_type": operation,
        "units_used": tokens,
        "resource_type": "llm_call",
        "request_metadata": {
            "model": model,
            "prompt_tokens": int(tokens * 0.7),
            "completion_tokens": int(tokens * 0.3),
            "cost_cents": cost_cents,
        },
    })


class TestGetMonthlyCost:

    @pytest.mark.asyncio
    async def test_sums_cost_from_jsonb(self, test_user, clean_database):
        """get_monthly_cost sums cost_cents from request_metadata JSONB."""
        await _record_openai_usage(test_user.id, "job_extraction", 1000, 1.5)
        await _record_openai_usage(test_user.id, "career_scrape", 2000, 0.5)

        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        result = await api_usage_dao.get_monthly_cost("openai", current_month)
        assert abs(result["total_cost_cents"] - 2.0) < 0.01
        assert result["request_count"] == 2

    @pytest.mark.asyncio
    async def test_zero_usage(self, test_user, clean_database):
        """No usage returns zero cost."""
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        result = await api_usage_dao.get_monthly_cost("openai", current_month)
        assert result["total_cost_cents"] == 0.0
        assert result["request_count"] == 0

    @pytest.mark.asyncio
    async def test_ignores_non_openai(self, test_user, clean_database):
        """Only openai service_type is counted."""
        await _record_openai_usage(test_user.id, "job_extraction", 1000, 1.5)
        await api_usage_dao.record_usage({
            "user_id": test_user.id,
            "service_type": "apollo",
            "operation_type": "enrich_person",
            "units_used": 10,
            "request_metadata": {"cost_cents": 999.0},
        })

        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")

        result = await api_usage_dao.get_monthly_cost("openai", current_month)
        assert abs(result["total_cost_cents"] - 1.5) < 0.01


class TestGetOpenAIUsageStats:

    @pytest.mark.asyncio
    async def test_returns_correct_shape(self, test_user, clean_database):
        """Stats response contains all expected fields."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_openai_usage_stats()

        assert "tokens_used" in result
        assert "cost_cents" in result
        assert "budget_cents" in result
        assert "budget_remaining_cents" in result
        assert "percent_used" in result
        assert "period" in result
        assert "by_operation" in result
        assert "by_user" in result

    @pytest.mark.asyncio
    async def test_zero_usage(self, test_user, clean_database):
        """With no usage, cost is 0 and budget remaining equals budget."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_openai_usage_stats()

        assert result["tokens_used"] == 0
        assert result["cost_cents"] == 0.0
        assert result["budget_remaining_cents"] == result["budget_cents"]
        assert result["percent_used"] == 0.0

    @pytest.mark.asyncio
    async def test_with_usage_data(self, test_user, clean_database):
        """Stats reflect actual usage records."""
        from melting.core.admin_manager import admin_manager

        await _record_openai_usage(test_user.id, "job_extraction", 1000, 2.5)
        await _record_openai_usage(test_user.id, "career_scrape", 500, 0.5)

        result = await admin_manager.get_openai_usage_stats()

        assert result["tokens_used"] == 1500
        assert abs(result["cost_cents"] - 3.0) < 0.01
        assert abs(result["budget_remaining_cents"] - (5000 - 3.0)) < 0.01

    @pytest.mark.asyncio
    async def test_percent_used_based_on_cost(self, test_user, clean_database):
        """Percent used is cost/budget, not tokens."""
        from melting.core.admin_manager import admin_manager

        await _record_openai_usage(test_user.id, "job_extraction", 10000, 250.0)

        result = await admin_manager.get_openai_usage_stats()

        expected_pct = round(250.0 / 5000 * 100, 1)
        assert result["percent_used"] == expected_pct

    @pytest.mark.asyncio
    async def test_budget_from_env(self, test_user, clean_database):
        """Budget reads from OPENAI_MONTHLY_BUDGET_CENTS env var."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_openai_usage_stats()
        assert result["budget_cents"] == 5000

    @pytest.mark.asyncio
    async def test_period_is_current_month(self, test_user, clean_database):
        """Period string matches current YYYY-MM."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_openai_usage_stats()

        now = datetime.now(timezone.utc)
        assert result["period"] == now.strftime("%Y-%m")


class TestGetOpenAICreditsRoute:

    @pytest.mark.asyncio
    async def test_admin_gets_200(self, client, test_user):
        """Admin user receives OpenAI usage stats."""
        token = _make_jwt(test_user.id, test_user.email, is_admin=True)
        response = await client.get(
            "/api/admin/credits/openai",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "tokens_used" in data["data"]
        assert "cost_cents" in data["data"]
        assert "budget_cents" in data["data"]

    @pytest.mark.asyncio
    async def test_non_admin_gets_403(self, client, second_user):
        """Non-admin user is rejected."""
        token = _make_jwt(second_user.id, second_user.email, is_admin=False)
        response = await client.get(
            "/api/admin/credits/openai",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_unauthenticated_gets_401(self, client):
        """Request without auth token is rejected."""
        response = await client.get("/api/admin/credits/openai")

        assert response.status_code == 401
