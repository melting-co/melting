"""
MCP Tools for Signal Operations

Tools for querying funding/hiring signals and market intelligence.
"""

from typing import Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.signals_manager import signals_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id

# =============================================================================
# SIGNAL QUERY TOOLS
# =============================================================================


@mcp.tool
async def get_recent_signals(
    days: int = 14,
    category: Optional[str] = None,
    signal_type: Optional[str] = None,
    limit: int = 50,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get recent funding/hiring signals.

    Use this to find out what companies raised funding, are hiring, or have recent news.

    Args:
        days: Look back period in days (default 14)
        category: Filter by category: 'company_funding', 'company_hiring', or 'market_trend'
        signal_type: Filter by type: 'funding', 'new_jobs', or 'news'
        limit: Maximum number of signals to return (default 50)

    Returns:
        List of signals with company info, type, date, and URL

    Example queries:
        - "What companies raised funding this week?" -> days=7, signal_type="funding"
        - "Who's hiring right now?" -> signal_type="new_jobs"
        - "Recent startup news" -> signal_type="news"
    """
    user_id = get_user_id(ctx)
    signals = await signals_manager.get_filtered_signals(
        user_id=user_id,
        days=days,
        limit=limit,
        category=category,
        signal_type=signal_type,
    )
    return {"signals": signals, "count": len(signals)}


@mcp.tool
async def get_company_signals(
    company_id: str,
    limit: int = 50,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get signals for a specific company.

    Use this to see all recent news, funding, and hiring activity for a company.

    Args:
        company_id: UUID of the company
        limit: Maximum number of signals to return (default 50)

    Returns:
        List of signals for the company sorted by date

    Example queries:
        - "What's the latest news about Stripe?"
        - "Has Anthropic raised funding recently?"
        - "Show me signals for company X"
    """
    signals = await signals_manager.get_signals_for_company(
        company_id=company_id,
        limit=limit,
    )

    # Format signals for MCP consumption
    formatted = [signals_manager._format_signal_for_frontend(s) for s in signals]
    return {"signals": formatted, "count": len(formatted)}


@mcp.tool
async def get_market_intelligence(
    days: int = 14,
    limit: int = 30,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get general market intelligence (signals not linked to specific companies).

    Use this for broader market trends and industry signals that aren't
    associated with a particular company in the database.

    Args:
        days: Look back period in days (default 14)
        limit: Maximum number of signals to return (default 30)

    Returns:
        List of unlinked market signals

    Example queries:
        - "What are the latest market trends?"
        - "Any industry-wide signals I should know about?"
    """
    signals = await signals_manager.get_market_intelligence(days=days, limit=limit)
    return {"signals": signals, "count": len(signals)}


@mcp.tool
async def get_hot_companies(
    days: int = 14,
    limit: int = 20,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get companies ranked by recent signal activity.

    Use this to identify the most active/newsworthy companies right now.
    Companies are ranked by total signal count (funding + hiring + news).

    Args:
        days: Look back period in days (default 14)
        limit: Maximum number of companies to return (default 20)

    Returns:
        List of companies with signal counts, sorted by activity:
        - company_id, company_name, company_domain, industry
        - signal_count (total), funding_count, hiring_count, news_count
        - latest_signal_date

    Example queries:
        - "Which companies are making news right now?"
        - "What are the hottest companies this week?"
        - "Who's been most active lately?"
    """
    companies = await signals_manager.get_hot_companies(days=days, limit=limit)
    return {"companies": companies, "count": len(companies)}
