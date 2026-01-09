"""
Base Usage Tracker - Provides shared CRUD operations for API usage tracking

All service-specific trackers (Apollo, Gmail, OpenAI) inherit from this base class.
Subclasses override quota methods to implement their specific quota logic.
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional

from melting_v2.core.infrastructure.logging import app_logger


class BaseUsageTracker(ABC):
    """
    Base class for API usage tracking.

    Provides shared CRUD operations. Subclasses override quota methods
    to implement service-specific quota logic.

    Attributes:
        service_type: Service identifier ('apollo', 'gmail', 'openai')
    """

    @property
    @abstractmethod
    def service_type(self) -> str:
        """Service type identifier. Must be implemented by subclass."""
        pass

    # =========================================================================
    # SHARED METHODS (inherited by all trackers)
    # =========================================================================

    async def track_usage(
        self,
        operation_type: str,
        units_used: int,
        user_id: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Record usage to the unified api_usage table.

        Args:
            operation_type: Type of operation (e.g., 'enrich_organization', 'send_email')
            units_used: Number of units consumed (credits/calls/tokens)
            user_id: User who performed the operation
            resource_type: Type of resource (e.g., 'company', 'contact', 'email')
            resource_id: ID of the resource
            metadata: Additional context for debugging/analytics
        """
        from melting_v2.core.dao.api_usage_dao import api_usage_dao

        await api_usage_dao.record_usage({
            "user_id": user_id,
            "service_type": self.service_type,
            "operation_type": operation_type,
            "units_used": units_used,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "request_metadata": metadata or {}
        })

        app_logger.info(
            f"{self.service_type.upper()}: {operation_type} used {units_used} units "
            f"(user={user_id}, resource={resource_type}:{resource_id})"
        )

    async def get_user_usage(
        self,
        user_id: str,
        period: str = 'month'
    ) -> Dict[str, Any]:
        """
        Get usage stats for a user in the current period.

        Args:
            user_id: User ID
            period: 'month' or 'day'

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "period": str,
                "period_value": str  # e.g., '2025-01' or '2025-01-15'
            }
        """
        from melting_v2.core.dao.api_usage_dao import api_usage_dao

        if period == 'day':
            today = datetime.now().strftime("%Y-%m-%d")
            usage = await api_usage_dao.get_user_daily_usage(
                user_id, self.service_type, today
            )
            return {
                "units_used": usage['units_used'],
                "request_count": usage['request_count'],
                "period": "day",
                "period_value": today
            }
        else:
            current_month = datetime.now().strftime("%Y-%m")
            usage = await api_usage_dao.get_user_monthly_usage(
                user_id, self.service_type, current_month
            )
            return {
                "units_used": usage['units_used'],
                "request_count": usage['request_count'],
                "period": "month",
                "period_value": current_month
            }

    async def get_total_usage(
        self,
        period: str = 'month'
    ) -> Dict[str, Any]:
        """
        Get total usage across all users in the current period.
        Used for global quota checks and admin dashboards.

        Args:
            period: 'month' or 'day'

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "period": str,
                "period_value": str
            }
        """
        from melting_v2.core.dao.api_usage_dao import api_usage_dao

        if period == 'day':
            today = datetime.now().strftime("%Y-%m-%d")
            usage = await api_usage_dao.get_daily_usage(self.service_type, today)
            return {
                "units_used": usage['units_used'],
                "request_count": usage['request_count'],
                "period": "day",
                "period_value": today
            }
        else:
            current_month = datetime.now().strftime("%Y-%m")
            usage = await api_usage_dao.get_monthly_usage(self.service_type, current_month)
            return {
                "units_used": usage['units_used'],
                "request_count": usage['request_count'],
                "period": "month",
                "period_value": current_month
            }

    async def get_usage_breakdown(
        self,
        user_id: str,
        period: str = 'month'
    ) -> Dict[str, Any]:
        """
        Get breakdown by operation type for a user.

        Args:
            user_id: User ID
            period: 'month' or 'day'

        Returns:
            {
                "total_units": int,
                "request_count": int,
                "operations": {"operation_name": units_used, ...}
            }
        """
        from melting_v2.core.dao.api_usage_dao import api_usage_dao

        now = datetime.now()

        if period == 'day':
            period_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            period_end = period_start.replace(hour=23, minute=59, second=59)
        else:
            period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            # End of month
            if now.month == 12:
                period_end = now.replace(year=now.year + 1, month=1, day=1)
            else:
                period_end = now.replace(month=now.month + 1, day=1)

        return await api_usage_dao.get_user_usage_breakdown(
            user_id, self.service_type, period_start, period_end
        )

    # =========================================================================
    # QUOTA METHODS (override in subclass as needed)
    # =========================================================================

    async def check_quota_available(
        self,
        units_needed: int,
        user_id: str
    ) -> bool:
        """
        Check if quota allows the operation.

        Default implementation: always returns True (no quota).
        Override in subclass to implement quota logic.

        Args:
            units_needed: Number of units needed for the operation
            user_id: User making the request

        Returns:
            True if operation is allowed

        Raises:
            ValidationException: If quota exceeded (in subclass implementations)
        """
        return True

    async def get_remaining_quota(
        self,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get remaining quota information.

        Default implementation: returns None (unlimited/no quota).
        Override in subclass to return quota details.

        Args:
            user_id: User ID

        Returns:
            None for unlimited, or dict with quota details:
            {
                "global_remaining": int,
                "user_remaining": int,
                "global_limit": int,
                "user_limit": int,
                "period": str  # 'month' or 'day'
            }
        """
        return None
