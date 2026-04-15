"""
Anthropic API Usage Tracker — analytics only.

Tracks cost in cents to the api_usage table. Budget enforcement is handled
by credit balances (per-user credit_balance_cents + global platform_credits).
"""

from melting.core.usage_tracking.base_usage_tracker import BaseUsageTracker


class AnthropicUsageTracker(BaseUsageTracker):
    """Anthropic API tracker. Inherits track_usage from BaseUsageTracker."""

    @property
    def service_type(self) -> str:
        return 'anthropic'


anthropic_usage_tracker = AnthropicUsageTracker()
