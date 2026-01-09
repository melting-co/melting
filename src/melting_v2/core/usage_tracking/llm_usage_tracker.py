"""
LLM API Usage Tracker
Manages token usage tracking and quota enforcement for OpenAI API

Extends BaseUsageTracker with daily global + per-user quota logic.
"""
import os
from datetime import datetime, timedelta
from typing import Any, Dict

from melting_v2.core.exceptions import ValidationException
from melting_v2.core.infrastructure.logging import app_logger
from melting_v2.core.usage_tracking.base_usage_tracker import BaseUsageTracker


class LLMUsageTracker(BaseUsageTracker):
    """
    LLM API tracker with global + per-user DAILY token budgets.

    Quota Logic:
    - Global daily limit: Total tokens available per day (shared pool)
    - Per-user daily quota: Each user gets a daily token allowance

    Why daily instead of monthly?
    - Prevents a user from burning entire budget in one day
    - Faster feedback loop - users see limits reset next day
    - Easier to adjust limits based on actual usage patterns
    - Aligns with how LLM costs spike (one bad prompt can cost $$$)

    Daily limits reset at midnight UTC.
    """

    @property
    def service_type(self) -> str:
        return 'openai'

    def __init__(self):
        # Global limit: Total tokens available per day
        daily_limit_env = os.getenv("LLM_DAILY_TOKENS")
        self.daily_limit = int(daily_limit_env) if daily_limit_env else 50000000

        # Per-user daily quota
        per_user_env = os.getenv("LLM_PER_USER_DAILY_TOKENS")
        self.per_user_daily = int(per_user_env) if per_user_env else 500000

    async def check_quota_available(
        self,
        units_needed: int,
        user_id: str
    ) -> bool:
        """
        Check if enough tokens remain (BOTH global and per-user) for today.

        Args:
            units_needed: Number of tokens needed for operation
            user_id: User making the request

        Returns:
            True if tokens available

        Raises:
            ValidationException: If insufficient tokens (global OR per-user)
        """
        # Admin users have unlimited quota
        from melting_v2.core.dao.users_dao import users_dao
        user = await users_dao.get_by_id(user_id)
        if user and user.is_admin:
            return True

        # CHECK 1: Global pool (all users combined) for today
        global_usage = await self.get_total_usage(period='day')
        global_used = global_usage['units_used']
        global_remaining = self.daily_limit - global_used

        if global_remaining < units_needed:
            raise ValidationException(
                f"LLM token budget exhausted for organization today. "
                f"Used {global_used:,}/{self.daily_limit:,} tokens. "
                f"Budget resets at {self._next_reset_time()}."
            )

        # CHECK 2: Per-user daily quota (fairness)
        user_usage = await self.get_user_usage(user_id, period='day')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_daily - user_used

        if user_remaining < units_needed:
            raise ValidationException(
                f"Your daily LLM token quota exhausted. "
                f"You've used {user_used:,}/{self.per_user_daily:,} tokens today. "
                f"Quota resets at {self._next_reset_time()}."
            )

        # Alert warnings
        if global_remaining < self.daily_limit * 0.1:
            app_logger.warning(
                f"Global LLM tokens running low: {global_remaining:,}/{self.daily_limit:,} remaining today"
            )

        if user_remaining < self.per_user_daily * 0.2:
            app_logger.warning(
                f"User {user_id} approaching daily LLM quota: {user_used:,}/{self.per_user_daily:,} used"
            )

        return True

    async def get_remaining_quota(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get remaining tokens for user and global pool for today.

        Args:
            user_id: User ID

        Returns:
            {
                "global_remaining": int,
                "user_remaining": int,
                "global_limit": int,
                "user_limit": int,
                "global_used": int,
                "user_used": int,
                "period": "day"
            }
        """
        # Get global usage for today
        global_usage = await self.get_total_usage(period='day')
        global_used = global_usage['units_used']
        global_remaining = self.daily_limit - global_used

        # Get user usage for today
        user_usage = await self.get_user_usage(user_id, period='day')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_daily - user_used

        return {
            "global_remaining": global_remaining,
            "user_remaining": user_remaining,
            "global_limit": self.daily_limit,
            "user_limit": self.per_user_daily,
            "global_used": global_used,
            "user_used": user_used,
            "period": "day"
        }

    def _next_reset_time(self) -> str:
        """Get next day at midnight UTC (when daily tokens reset)"""
        now = datetime.utcnow()
        tomorrow = now + timedelta(days=1)
        midnight = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
        return midnight.strftime("%Y-%m-%d %H:%M UTC")


# Singleton instance
llm_usage_tracker = LLMUsageTracker()
