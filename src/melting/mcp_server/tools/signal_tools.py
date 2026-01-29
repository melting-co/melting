"""
MCP Tools for Signal Operations

Tools for querying funding/hiring signals and market intelligence.
"""

from typing import Annotated, Literal, Optional

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.signals_manager import signals_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.signal_responses import (
    HotCompanyListResult,
    SignalListResult,
)

# Type aliases for common Literal types
SignalCategory = Literal["company_funding", "company_hiring", "market_trend"]
SignalType = Literal["funding", "new_jobs", "news"]

# =============================================================================
# SIGNAL QUERY TOOLS
# =============================================================================


@mcp.tool
async def get_recent_signals(
    days: Annotated[int, Field(description="Look back period in days", ge=1, le=90)] = 14,
    category: Annotated[Optional[SignalCategory], Field(description="Filter: company_funding, company_hiring, market_trend")] = None,
    signal_type: Annotated[Optional[SignalType], Field(description="Filter: funding, new_jobs, news")] = None,
    limit: Annotated[int, Field(description="Max signals to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
) -> SignalListResult:
    """
    Get recent funding/hiring signals to identify outreach opportunities.

    Use this to find companies that recently raised funding (good time to reach out),
    are actively hiring (your target role), or have recent news (conversation starter).

    Example queries:
    - "What companies raised funding this week?" → days=7, signal_type="funding"
    - "Who's hiring right now?" → signal_type="new_jobs"
    - "Recent startup news" → signal_type="news"
    """
    signals = await signals_manager.get_filtered_signals(
        user_id=user_id,
        days=days,
        limit=limit,
        category=category,
        signal_type=signal_type,
    )
    return SignalListResult(signals=signals, count=len(signals))


@mcp.tool
async def get_company_signals(
    company_id: Annotated[str, Field(description="UUID of the company")],
    limit: Annotated[int, Field(description="Max signals to return", ge=1, le=500)] = 50,
) -> SignalListResult:
    """
    Get all signals for a specific company to prepare for outreach.

    Check this before reaching out to a company - recent funding, hiring,
    or news gives you relevant talking points for personalized outreach.
    """
    signals = await signals_manager.get_signals_for_company(
        company_id=company_id,
        limit=limit,
    )

    # Format signals for MCP consumption
    formatted = [signals_manager._format_signal_for_frontend(s) for s in signals]
    return SignalListResult(signals=formatted, count=len(formatted))


@mcp.tool
async def get_hot_companies(
    days: Annotated[int, Field(description="Look back period in days", ge=1, le=90)] = 14,
    limit: Annotated[int, Field(description="Max companies to return", ge=1, le=100)] = 20,
) -> HotCompanyListResult:
    """
    Get companies ranked by recent signal activity - best targets for outreach.

    Use this to prioritize which companies to research and contact.
    High signal activity means the company is growing and more likely responsive.
    Returns signal counts (funding, hiring, news) to help prioritize.
    """
    companies = await signals_manager.get_hot_companies(days=days, limit=limit)
    return HotCompanyListResult(companies=companies, count=len(companies))
