"""
Gmail API Usage Tracker

Tracks Gmail API usage and enforces daily quotas to stay within Google's limits.
Extends BaseUsageTracker with daily per-user quota logic.

Google's Gmail Limits:
- Free Gmail accounts: 500 emails/day
- Google Workspace accounts: 2,000 emails/day

We enforce conservative limits to leave buffer room and prevent account suspension.
"""
import os
from datetime import datetime, timedelta
from typing import Any, Dict

from melting.core.exceptions import ValidationException
from melting.core.usage_tracking.base_usage_tracker import BaseUsageTracker
from melting.infra.logging import app_logger


class GmailUsageTracker(BaseUsageTracker):
    """
    Gmail API tracker with per-user DAILY quotas.

    Quota Logic:
    - Per-user daily limit to stay within Google's sending limits
    - Conservative defaults (400/day) to leave buffer for manual sends

    Google enforces daily limits (not per-minute), so we track cumulative
    daily sends to prevent account suspension.
    """

    @property
    def service_type(self) -> str:
        return 'gmail'

    def __init__(self):
        # Per-user daily quota (conservative to leave room for manual sends)
        # Google's limits: Free=500/day, Workspace=2000/day
        # Default to 400 (safe for free accounts, can be overridden via env)
        per_user_env = os.getenv("GMAIL_DAILY_SEND_LIMIT")
        self.per_user_daily = int(per_user_env) if per_user_env else 400

    async def check_quota_available(
        self,
        units_needed: int,
        user_id: str
    ) -> bool:
        """
        Check if user has remaining daily send quota.

        Args:
            units_needed: Number of emails to send
            user_id: User making the request

        Returns:
            True if quota available

        Raises:
            ValidationException: If daily limit exceeded
        """
        # Admin users have unlimited quota
        from melting.core.dao.users_dao import users_dao
        user = await users_dao.get_by_id(user_id)
        if user and user.is_admin:
            return True

        # Check per-user daily quota
        user_usage = await self.get_user_usage(user_id, period='day')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_daily - user_used

        if user_remaining < units_needed:
            raise ValidationException(
                f"Daily email sending limit reached. "
                f"You've sent {user_used}/{self.per_user_daily} emails today. "
                f"Limit resets at {self._next_reset_time()}."
            )

        # Warn when approaching limit
        if user_remaining < self.per_user_daily * 0.2:
            app_logger.warning(
                f"User {user_id} approaching daily Gmail quota: "
                f"{user_used}/{self.per_user_daily} sent"
            )

        return True

    async def get_remaining_quota(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get remaining daily send quota for user.

        Args:
            user_id: User ID

        Returns:
            {
                "user_remaining": int,
                "user_limit": int,
                "user_used": int,
                "period": "day",
                "resets_at": str
            }
        """
        user_usage = await self.get_user_usage(user_id, period='day')
        user_used = user_usage['units_used']
        user_remaining = self.per_user_daily - user_used

        return {
            "user_remaining": user_remaining,
            "user_limit": self.per_user_daily,
            "user_used": user_used,
            "period": "day",
            "resets_at": self._next_reset_time()
        }

    def _next_reset_time(self) -> str:
        """Get next day at midnight UTC (when daily quota resets)"""
        now = datetime.utcnow()
        tomorrow = now + timedelta(days=1)
        midnight = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
        return midnight.strftime("%Y-%m-%d %H:%M UTC")


# Singleton instance
gmail_usage_tracker = GmailUsageTracker()
