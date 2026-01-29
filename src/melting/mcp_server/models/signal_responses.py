"""
MCP Response Models for Signal Tools

Result models for signal/market intelligence queries.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from typing import Any, Dict, List

from pydantic import BaseModel

# =============================================================================
# List/Collection Result Models (for LLM output schema visibility)
# =============================================================================


class SignalListResult(BaseModel):
    """Result of querying signals."""

    signals: List[Dict[str, Any]]
    count: int


class HotCompanyListResult(BaseModel):
    """Result of getting hot companies ranked by signal activity."""

    companies: List[Dict[str, Any]]
    count: int
