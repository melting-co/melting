"""
Apollo API Credit Tracker
Manages credit usage tracking and quota enforcement for Apollo.io API
"""
import os
from datetime import datetime
from typing import Any, Dict, Optional

from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException


class ApolloUsageTracker:
    """
    Tracks Apollo API credit usage with two-level limits:
    1. Global limit - Total credits for organization (shared pool)
    2. Per-user quota - Individual user limit (equal distribution)

    This prevents both:
    - Total exhaustion of shared API key credits
    - Monopolization by single user (fairness)
    """

    def __init__(self):
        # Global limit: Total credits available per month
        self.monthly_limit = int(os.getenv("APOLLO_MONTHLY_CREDITS"))

        # Per-user quota: Each user gets equal share
        self.per_user_quota = int(os.getenv("APOLLO_PER_USER_CREDITS"))

    async def check_credits_available(
        self,
        credits_needed: int,
        user_id: str
    ) -> bool:
        """
        Check if enough credits remain (BOTH global and per-user).

        Args:
            credits_needed: Number of credits needed for operation
            user_id: User making the request

        Returns:
            True if credits available

        Raises:
            ValidationException: If insufficient credits (global OR per-user)
        """
        from melting.core.dao.apollo_usage_dao import apollo_usage_dao

        current_month = datetime.now().strftime("%Y-%m")

        # CHECK 1: Global pool (all users combined)
        global_usage = await apollo_usage_dao.get_monthly_usage(current_month)
        global_used = global_usage['credits_used']
        global_remaining = self.monthly_limit - global_used

        if global_remaining < credits_needed:
            raise ValidationException(
                f"Apollo credits exhausted for organization. "
                f"Used {global_used}/{self.monthly_limit} this month. "
                f"Credits reset on {self._next_reset_date()}."
            )

        # CHECK 2: Per-user quota (fairness)
        user_usage = await apollo_usage_dao.get_user_monthly_usage(user_id, current_month)
        user_used = user_usage['credits_used']
        user_remaining = self.per_user_quota - user_used

        if user_remaining < credits_needed:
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

    async def track_usage(
        self,
        operation_type: str,
        credits_used: int,
        user_id: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Record credit usage for observability.

        Args:
            operation_type: Type of operation (e.g., 'enrich_organization')
            credits_used: Number of credits consumed
            user_id: User who performed the operation
            resource_type: Type of resource (e.g., 'company', 'contact')
            resource_id: ID of the resource
            metadata: Additional context for debugging
        """
        from melting.core.dao.apollo_usage_dao import apollo_usage_dao

        await apollo_usage_dao.record_usage({
            "operation_type": operation_type,
            "credits_used": credits_used,
            "user_id": user_id,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "request_metadata": metadata or {}
        })

        app_logger.info(
            f"Apollo: {operation_type} used {credits_used} credits "
            f"(user={user_id}, resource={resource_type}:{resource_id})"
        )

    async def get_remaining_credits(self, user_id: str) -> Dict[str, int]:
        """
        Get remaining credits for user and global pool.

        Args:
            user_id: User ID

        Returns:
            {
                "global_remaining": int,
                "user_remaining": int,
                "global_limit": int,
                "user_quota": int,
                "global_used": int,
                "user_used": int
            }
        """
        from melting.core.dao.apollo_usage_dao import apollo_usage_dao

        current_month = datetime.now().strftime("%Y-%m")

        # Get global usage
        global_usage = await apollo_usage_dao.get_monthly_usage(current_month)
        global_used = global_usage['credits_used']
        global_remaining = self.monthly_limit - global_used

        # Get user usage
        user_usage = await apollo_usage_dao.get_user_monthly_usage(user_id, current_month)
        user_used = user_usage['credits_used']
        user_remaining = self.per_user_quota - user_used

        return {
            "global_remaining": global_remaining,
            "user_remaining": user_remaining,
            "global_limit": self.monthly_limit,
            "user_quota": self.per_user_quota,
            "global_used": global_used,
            "user_used": user_used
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
