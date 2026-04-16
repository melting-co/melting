"""
Tests for credit balance tracking — DAO, manager, and route layers.

Covers:
- users_dao: get_credit_balance, get_credit_summary, deduct_credits, set_credit_balance
- platform_credits_dao: get_balance, set_balance, deduct
- agent_runs_dao: get_total_cost_for_user, get_spend_for_user
- admin_dao: get_agent_spend_summary
- user_manager: get_credits
- admin_manager: get_agent_spend_summary, get_user_agent_spend, set_user_credit_balance,
                 get_global_credits, set_global_credits
"""

import pytest
from decimal import Decimal

from melting.core.dao.users_dao import users_dao
from melting.core.dao.agent_runs_dao import agent_runs_dao
from melting.core.dao.admin_dao import admin_dao
from melting.core.dao.platform_credits_dao import platform_credits_dao
from melting.core.auth.auth_utils import generate_password_hash
from melting.core.exceptions import ValidationException


class TestUsersDaoCredits:
    """Tests for credit balance DAO operations on the users table."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_default_balance_is_500(self, clean_database):
        """New users get 500 cents ($5.00) default balance."""
        user = await users_dao.create(
            email="new@example.com",
            password_hash=generate_password_hash("Pass123!"),
        )
        balance = await users_dao.get_credit_balance(user.id)
        assert balance == 500

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_deduct_credits(self, test_user):
        """Deduct reduces balance and returns new value."""
        initial = await users_dao.get_credit_balance(test_user.id)
        new_balance = await users_dao.deduct_credits(test_user.id, 200)
        assert new_balance == initial - 200

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_deduct_credits_allows_negative(self, test_user):
        """Deduction can push balance below zero."""
        new_balance = await users_dao.deduct_credits(test_user.id, 9999)
        assert new_balance < 0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_credit_balance(self, test_user):
        """Set balance to an explicit amount."""
        new_balance = await users_dao.set_credit_balance(test_user.id, 1000)
        assert new_balance == 1000

        fetched = await users_dao.get_credit_balance(test_user.id)
        assert fetched == 1000

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_credit_balance_to_zero(self, test_user):
        """Set balance to zero."""
        new_balance = await users_dao.set_credit_balance(test_user.id, 0)
        assert new_balance == 0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_credit_summary_no_runs(self, test_user):
        """Summary with no agent runs shows balance and zero spend."""
        result = await users_dao.get_credit_summary(test_user.id)
        assert result["credit_balance_cents"] == 500
        assert result["total_spent_cents"] == 0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_credit_summary_with_runs(self, test_user):
        """Summary includes total cost from agent_runs."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="test-model", concurrency_limit=5,
        )
        await agent_runs_dao.update_status(
            run.id, "completed", total_cost_cents=Decimal("150"), completed_at=run.created_at,
            total_input_tokens=100, total_output_tokens=50, tool_call_count=1,
        )

        result = await users_dao.get_credit_summary(test_user.id)
        assert result["credit_balance_cents"] == 500
        assert result["total_spent_cents"] == 150



class TestAgentRunsDaoSpend:
    """Tests for agent spend query methods."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_total_cost_no_runs(self, test_user):
        """Zero cost when user has no runs."""
        total = await agent_runs_dao.get_total_cost_for_user(test_user.id)
        assert total == 0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_total_cost_with_runs(self, test_user):
        """Sums cost across multiple completed runs."""
        for cost in [Decimal("100"), Decimal("250")]:
            run = await agent_runs_dao.create(
                user_id=test_user.id, type="chat", model="test-model", concurrency_limit=5,
            )
            await agent_runs_dao.update_status(
                run.id, "completed", total_cost_cents=cost, completed_at=run.created_at,
                total_input_tokens=100, total_output_tokens=50, tool_call_count=1,
            )

        total = await agent_runs_dao.get_total_cost_for_user(test_user.id)
        assert total == 350

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_spend_for_user_empty(self, test_user):
        """No runs returns empty lists."""
        result = await agent_runs_dao.get_spend_for_user(test_user.id)
        assert result["by_day"] == []
        assert result["runs"] == []

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_spend_for_user_with_data(self, test_user):
        """Returns by_day aggregation and individual runs."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="test-model", concurrency_limit=5,
        )
        await agent_runs_dao.update_status(
            run.id, "completed", total_cost_cents=Decimal("200"), completed_at=run.created_at,
            total_input_tokens=500, total_output_tokens=250, tool_call_count=3,
        )

        result = await agent_runs_dao.get_spend_for_user(test_user.id)

        assert len(result["by_day"]) == 1
        assert result["by_day"][0]["run_count"] == 1
        assert result["by_day"][0]["cost_cents"] == 200

        assert len(result["runs"]) == 1
        assert result["runs"][0]["model"] == "test-model"
        assert result["runs"][0]["status"] == "completed"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_spend_for_user_limits_to_50_runs(self, test_user):
        """Runs list is capped at 50."""
        for _ in range(55):
            run = await agent_runs_dao.create(
                user_id=test_user.id, type="chat", model="test-model", concurrency_limit=100,
            )
            await agent_runs_dao.update_status(
                run.id, "completed", total_cost_cents=Decimal("1"), completed_at=run.created_at,
                total_input_tokens=1, total_output_tokens=1, tool_call_count=0,
            )

        result = await agent_runs_dao.get_spend_for_user(test_user.id)
        assert len(result["runs"]) == 50


class TestAdminDaoAgentSpend:
    """Tests for admin agent spend summary query."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_empty_summary(self, test_user):
        """No agent runs returns empty list."""
        result = await admin_dao.get_agent_spend_summary()
        assert result == []

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_summary_aggregates_by_user(self, test_user, second_user):
        """Summary groups runs by user with correct totals."""
        for cost in [Decimal("100"), Decimal("200")]:
            run = await agent_runs_dao.create(
                user_id=test_user.id, type="chat", model="test-model", concurrency_limit=5,
            )
            await agent_runs_dao.update_status(
                run.id, "completed", total_cost_cents=cost, completed_at=run.created_at,
                total_input_tokens=100, total_output_tokens=50, tool_call_count=1,
            )

        run = await agent_runs_dao.create(
            user_id=second_user.id, type="chat", model="test-model", concurrency_limit=5,
        )
        await agent_runs_dao.update_status(
            run.id, "completed", total_cost_cents=Decimal("50"), completed_at=run.created_at,
            total_input_tokens=100, total_output_tokens=50, tool_call_count=1,
        )

        result = await admin_dao.get_agent_spend_summary()

        assert len(result) == 2
        assert result[0]["total_spent_cents"] == 300
        assert result[0]["run_count"] == 2
        assert result[1]["total_spent_cents"] == 50
        assert result[1]["run_count"] == 1


class TestUserManagerCredits:
    """Tests for user_manager.get_credits."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_credits_shape(self, test_user):
        """Returns dict with credit_balance_cents and total_spent_cents."""
        from melting.core.user_manager import user_manager

        result = await user_manager.get_credits(test_user.id)

        assert "credit_balance_cents" in result
        assert "total_spent_cents" in result
        assert result["credit_balance_cents"] == 500
        assert result["total_spent_cents"] == 0


class TestAdminManagerCredits:
    """Tests for admin_manager agent spend and credit adjustment."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_agent_spend_summary(self, test_user):
        """Delegates to admin_dao and returns list."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_agent_spend_summary()
        assert isinstance(result, list)

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_user_agent_spend_enriches_with_email(self, test_user):
        """Adds email and credit_balance_cents to spend data."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_user_agent_spend(test_user.id)

        assert result["email"] == test_user.email
        assert result["credit_balance_cents"] == 500
        assert "by_day" in result
        assert "runs" in result

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_user_agent_spend_not_found(self, clean_database):
        """Non-existent user raises ResourceNotFoundException."""
        from melting.core.admin_manager import admin_manager
        from melting.core.exceptions import ResourceNotFoundException

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.get_user_agent_spend("00000000-0000-0000-0000-000000000000")

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_user_credit_balance(self, test_user, second_user):
        """Admin can set another user's balance."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.set_user_credit_balance(
            user_id=second_user.id, balance_cents=2000, admin_user_id=test_user.id,
        )

        assert result["credit_balance_cents"] == 2000
        assert result["user_id"] == second_user.id

        balance = await users_dao.get_credit_balance(second_user.id)
        assert balance == 2000

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_credits_self_adjust_blocked(self, test_user):
        """Admin cannot adjust their own credits."""
        from melting.core.admin_manager import admin_manager

        with pytest.raises(ValidationException, match="Cannot adjust your own credits"):
            await admin_manager.set_user_credit_balance(
                user_id=test_user.id, balance_cents=9999, admin_user_id=test_user.id,
            )

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_credits_user_not_found(self, test_user):
        """Setting credits for non-existent user raises ResourceNotFoundException."""
        from melting.core.admin_manager import admin_manager
        from melting.core.exceptions import ResourceNotFoundException

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.set_user_credit_balance(
                user_id="00000000-0000-0000-0000-000000000000",
                balance_cents=100,
                admin_user_id=test_user.id,
            )


class TestPlatformCreditsDao:
    """Tests for the platform_credits single-row table DAO."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_balance_default(self, clean_database):
        """Default balance is zero after reset."""
        result = await platform_credits_dao.get_balance()
        assert result["balance_cents"] == 0
        assert result["initial_balance_cents"] == 0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_balance(self, clean_database):
        """Set balance updates both balance and initial_balance."""
        result = await platform_credits_dao.set_balance(5000)
        assert result["balance_cents"] == 5000
        assert result["initial_balance_cents"] == 5000

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_deduct(self, clean_database):
        """Deduct reduces balance and returns new value with initial."""
        await platform_credits_dao.set_balance(5000)
        result = await platform_credits_dao.deduct(200)
        assert result["balance_cents"] == 4800
        assert result["initial_balance_cents"] == 5000

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_deduct_allows_negative(self, clean_database):
        """Deduction can push balance below zero."""
        await platform_credits_dao.set_balance(100)
        result = await platform_credits_dao.deduct(500)
        assert result["balance_cents"] == -400

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_balance_after_operations(self, clean_database):
        """Balance reflects set + deduct operations."""
        await platform_credits_dao.set_balance(10000)
        await platform_credits_dao.deduct(300)
        result = await platform_credits_dao.get_balance()
        assert result["balance_cents"] == 9700
        assert result["initial_balance_cents"] == 10000


class TestAdminManagerGlobalCredits:
    """Tests for admin_manager global credit operations."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_global_credits_default(self, clean_database):
        """Returns zero balance with zero percent used."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.get_global_credits()
        assert result["balance_cents"] == 0
        assert result["initial_balance_cents"] == 0
        assert result["spent_cents"] == 0
        assert result["percent_used"] == 0.0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_set_global_credits(self, clean_database):
        """Sets balance and returns updated values."""
        from melting.core.admin_manager import admin_manager

        result = await admin_manager.set_global_credits(10000)
        assert result["balance_cents"] == 10000
        assert result["initial_balance_cents"] == 10000

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_global_credits_spend_tracking(self, clean_database):
        """Spent and percent_used reflect deductions."""
        from melting.core.admin_manager import admin_manager

        await admin_manager.set_global_credits(10000)
        await platform_credits_dao.deduct(2500)

        result = await admin_manager.get_global_credits()
        assert result["balance_cents"] == 7500
        assert result["initial_balance_cents"] == 10000
        assert result["spent_cents"] == 2500
        assert result["percent_used"] == 25.0
