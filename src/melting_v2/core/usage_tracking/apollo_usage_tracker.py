"""
Apollo API Credit Tracker
Manages credit usage tracking and quota enforcement for Apollo.io API

Extends BaseUsageTracker with monthly global + per-user quota logic.
"""
import os
from datetime import datetime
from typing import Any, Dict

from melting_v2.core.exceptions import ValidationException
from melting_v2.core.infrastructure.logging import app_logger
from melting_v2.core.usage_tracking.base_usage_tracker import BaseUsageTracker


class ApolloUsageTracker(BaseUsageTracker):
    """
    Apollo API tracker with global + per-user MONTHLY quotas.

    Quota Logic:
    - Global limit: Total credits available per month (shared pool)
    - Per-user quota: Each user gets equal share (fairness)

    This prevents both:
    - Total exhaustion of shared API key credits
    - Monopolization by single user
    """

    @property
    def service_type(self) -> str:
        return 'apollo'

    def __init__(self):
        # Global limit: Total credits available per month
        self.monthly_limit = int(os.getenv("APOLLO_MONTHLY_CREDITS"))

        # Per-user quota: Each user gets equal share
        self.per_user_quota = int(os.getenv("APOLLO_PER_USER_CREDITS"))

    async def check_quota_available(
        self,
        units_needed: int,
        user_id: str
    ) -> bool:
        """
        Check if enough credits remain (BOTH global and per-user).

        Args:
            units_needed: Number of credits needed for operation
            user_id: User making the request

        Returns:
            True if credits available

        Raises:
            ValidationException: If insufficient credits (global OR per-user)
        """
        # Admin users have unlimited quota
        from melting_v2.core.dao.users_dao import users_dao
        user = await users_dao.get_by_id(user_id)
        if user and user.is_admin:
            return True

        # CHECK 1: Global pool (all users combined)
        global_usage = await self.get_total_usage(period='month')
        global_used = global_usage['units_used']
        global_remaining = self.monthly_limit - global_used

        if global_remaining < units_needed:
            raise ValidationException(
                f"Apollo credits exhausted for organization. "
                f"Used {global_used}/{self.monthly_limit} this month. "
                f"Credits reset on {self._next_reset_date()}."
            )

        # CHECK 2: Per-user quota (fairness)
        user_usage = await self.get_user_usage(user_id, period='month')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_quota - user_used

        if user_remaining < units_needed:
            raise ValidationException(
                f"Your Apollo credit quota exhausted. "
                f"You've used {user_used}/{self.per_user_quota} credits this month. "
                f"Credits reset on {self._next_reset_date()}."
            )

        # Alert warnings
        if global_remaining < self.monthly_limit * 0.1:
            app_logger.warning(
                f"Global Apollo credits running low: {global_remaining}/{self.monthly_limit} remaining"
            )

        if user_remaining < self.per_user_quota * 0.2:
            app_logger.warning(
                f"User {user_id} approaching quota: {user_used}/{self.per_user_quota} used"
            )

        return True

    async def get_remaining_quota(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get remaining credits for user and global pool.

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
                "period": "month"
            }
        """
        # Get global usage
        global_usage = await self.get_total_usage(period='month')
        global_used = global_usage['units_used']
        global_remaining = self.monthly_limit - global_used

        # Get user usage
        user_usage = await self.get_user_usage(user_id, period='month')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_quota - user_used

        return {
            "global_remaining": global_remaining,
            "user_remaining": user_remaining,
            "global_limit": self.monthly_limit,
            "user_limit": self.per_user_quota,
            "global_used": global_used,
            "user_used": user_used,
            "period": "month"
        }

    def _next_reset_date(self) -> str:
        """Get next month's first day (when credits reset)"""
        now = datetime.now()
        if now.month == 12:
            next_month = datetime(now.year + 1, 1, 1)
        else:
            next_month = datetime(now.year, now.month + 1, 1)
        return next_month.strftime("%Y-%m-%d")


# Singleton instance
apollo_usage_tracker = ApolloUsageTracker()
