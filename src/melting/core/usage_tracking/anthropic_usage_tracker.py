"""
Anthropic API Usage Tracker
Manages cost tracking and budget enforcement for Claude agent runs.

Extends BaseUsageTracker with rolling 30-day global + per-user quota logic.
Tracks cost in cents (not tokens) because models have different pricing.
"""
import os
from typing import Any, Dict, Optional

from melting.core.exceptions import ValidationException
from melting.core.usage_tracking.base_usage_tracker import BaseUsageTracker
from melting.infra.logging import app_logger

# Threshold at which soft warning fires (fraction of per-user limit)
_SOFT_WARNING_THRESHOLD = 0.80
_ROLLING_DAYS = 30


class AnthropicUsageTracker(BaseUsageTracker):
    """
    Anthropic API tracker with global + per-user cost budgets.

    Uses a rolling 30-day window (not calendar month) so budget is fair
    regardless of when a user signs up.

    Units are cost in cents (not tokens) because Haiku and Sonnet
    have different pricing. This normalizes budget across models.
    """

    @property
    def service_type(self) -> str:
        return 'anthropic'

    def __init__(self):
        # Global limit: Total cost in cents per 30 days (default $50)
        global_env = os.getenv("ANTHROPIC_MONTHLY_BUDGET_CENTS")
        self.monthly_limit = int(global_env) if global_env else 5000

        # Per-user limit: Cost in cents per 30 days (default $10)
        per_user_env = os.getenv("ANTHROPIC_PER_USER_MONTHLY_CENTS")
        self.per_user_monthly = int(per_user_env) if per_user_env else 1000

    async def _get_user_usage(self, user_id: str) -> int:
        """Get user's cost in cents over the rolling window."""
        from melting.core.dao.api_usage_dao import api_usage_dao
        usage = await api_usage_dao.get_user_rolling_usage(
            user_id, self.service_type, days=_ROLLING_DAYS,
        )
        return usage['units_used']

    async def _get_global_usage(self) -> int:
        """Get total cost in cents across all users over the rolling window."""
        from melting.core.dao.api_usage_dao import api_usage_dao
        usage = await api_usage_dao.get_rolling_usage(
            self.service_type, days=_ROLLING_DAYS,
        )
        return usage['units_used']

    async def check_quota_available(
        self,
        units_needed: int,
        user_id: str
    ) -> bool:
        """Check if budget allows a new run. Raises if exceeded."""
        # Admin users have unlimited quota
        from melting.core.dao.users_dao import users_dao
        user = await users_dao.get_by_id(user_id)
        if user and user.is_admin:
            return True

        # CHECK 1: Global pool (all users combined)
        global_used = await self._get_global_usage()
        global_remaining = self.monthly_limit - global_used

        if global_remaining < units_needed:
            raise ValidationException(
                "The platform's assistant budget has been reached. "
                "Usage is measured over a rolling 30-day window."
            )

        # CHECK 2: Per-user limit
        user_used = await self._get_user_usage(user_id)
        user_remaining = self.per_user_monthly - user_used

        if user_remaining < units_needed:
            raise ValidationException(
                "Your assistant budget has been reached. "
                "Usage is measured over a rolling 30-day window."
            )

        # Log warnings when approaching limits
        if global_remaining < self.monthly_limit * 0.1:
            app_logger.warning(
                f"Global Anthropic budget running low: {global_remaining}/{self.monthly_limit} cents remaining"
            )

        if user_remaining < self.per_user_monthly * 0.2:
            app_logger.warning(
                f"User {user_id} approaching budget: {user_used}/{self.per_user_monthly} cents used"
            )

        return True

    async def check_soft_warning(self, user_id: str, run_id: str) -> Optional[Dict[str, Any]]:
        """Check if user has crossed the soft warning threshold.

        Returns warning payload if user > 80% of limit, None otherwise.
        """
        from melting.core.dao.users_dao import users_dao
        user = await users_dao.get_by_id(user_id)
        if user and user.is_admin:
            return None

        user_used = await self._get_user_usage(user_id)

        if user_used < self.per_user_monthly * _SOFT_WARNING_THRESHOLD:
            return None

        percent_used = int((user_used / self.per_user_monthly) * 100)
        return {
            "run_id": run_id,
            "user_used_cents": user_used,
            "user_limit_cents": self.per_user_monthly,
            "percent_used": percent_used,
            "message": f"You've used {percent_used}% of your assistant budget (rolling 30 days).",
        }

    async def get_remaining_quota(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """Get remaining budget for user and global pool."""
        global_used = await self._get_global_usage()
        user_used = await self._get_user_usage(user_id)

        return {
            "global_remaining": self.monthly_limit - global_used,
            "user_remaining": self.per_user_monthly - user_used,
            "global_limit": self.monthly_limit,
            "user_limit": self.per_user_monthly,
            "global_used": global_used,
            "user_used": user_used,
            "period": "rolling_30_days",
        }


anthropic_usage_tracker = AnthropicUsageTracker()
