"""
Gmail API Usage Tracker

Tracks Gmail API usage for visibility - no quota enforcement.
Extends BaseUsageTracker with default (unlimited) quota behavior.
"""
from melting_v2.core.usage_tracking.base_usage_tracker import BaseUsageTracker


class GmailUsageTracker(BaseUsageTracker):
    """
    Gmail API tracker - no quotas, just tracking for visibility.

    Unlike Apollo and LLM trackers, Gmail has no quota limits.
    Uses default BaseUsageTracker behavior for check_quota_available (always True)
    and get_remaining_quota (returns None for unlimited).
    """

    @property
    def service_type(self) -> str:
        return 'gmail'

    # No overrides needed - uses base class defaults (no quota)
    # - check_quota_available() → always returns True
    # - get_remaining_quota() → returns None (unlimited)


# Singleton instance
gmail_usage_tracker = GmailUsageTracker()
