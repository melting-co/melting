"""
MCP Tools for Signal Operations

Tools for querying funding/hiring signals and market intelligence.
"""

from typing import Annotated, Literal, Optional, Union

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.signals_manager import signals_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id, require_admin_user_id
from melting.mcp_server.models.signal_responses import (
    HotCompanyListResult,
    PendingSignalCreatedResult,
    PendingSignalDuplicateResult,
    PendingSignalListResult,
    ResolveResult,
    SignalCreatedResult,
    SignalDuplicateResult,
    SignalListResult,
)

QuerySignalCategory = Literal["company_funding", "company_hiring", "market_trend"]
SignalCategory = Literal["company_funding", "company_hiring"]
SignalType = Literal["funding", "hiring", "news"]
ResolutionMethod = Literal["search", "apollo", "manual"]


@mcp.tool
async def get_recent_signals(
    days: Annotated[int, Field(description="Look back period in days", ge=1, le=90)] = 14,
    category: Annotated[Optional[QuerySignalCategory], Field(description="Filter: company_funding, company_hiring, market_trend")] = None,
    signal_type: Annotated[Optional[SignalType], Field(description="Filter: funding, hiring, news")] = None,
    limit: Annotated[int, Field(description="Max signals to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
) -> SignalListResult:
    """
    Get recent funding/hiring signals to identify outreach opportunities.

    Use this to find companies that recently raised funding (good time to reach out),
    are actively hiring (your target role), or have recent news (conversation starter).

    Example queries:
    - "What companies raised funding this week?" → days=7, signal_type="funding"
    - "Who's hiring right now?" → signal_type="hiring"
    - "Recent startup news" → signal_type="news"
    """
    result = await signals_manager.get_filtered_signals(
        user_id=user_id,
        days=days,
        limit=limit,
        category=category,
        signal_type=signal_type,
    )
    return SignalListResult(signals=result.signals, count=result.total_count)


@mcp.tool
async def get_company_signals(
    company_id: Annotated[str, Field(description="UUID of the company")],
    limit: Annotated[int, Field(description="Max signals to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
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

    formatted = [signals_manager.format_signal_for_frontend(s) for s in signals]
    return SignalListResult(signals=formatted, count=len(formatted))


@mcp.tool
async def get_hot_companies(
    days: Annotated[int, Field(description="Look back period in days", ge=1, le=90)] = 14,
    limit: Annotated[int, Field(description="Max companies to return", ge=1, le=100)] = 20,
    user_id: str = Depends(get_current_user_id),
) -> HotCompanyListResult:
    """
    Get companies ranked by recent signal activity - best targets for outreach.

    Use this to prioritize which companies to research and contact.
    High signal activity means the company is growing and more likely responsive.
    Returns signal counts (funding, hiring, news) to help prioritize.
    """
    companies = await signals_manager.get_hot_companies(days=days, limit=limit)
    return HotCompanyListResult(companies=companies, count=len(companies))


@mcp.tool
async def save_raw_signal(
    company_name: Annotated[str, Field(description="Extracted company name")],
    category: Annotated[SignalCategory, Field(description="Signal category")],
    signal_type: Annotated[SignalType, Field(description="Signal type")],
    source: Annotated[str, Field(description="Source identifier (e.g., 'builtin_nyc')")],
    source_url: Annotated[str, Field(description="Full URL of the source article/page (dedup key)")],
    title: Annotated[str, Field(description="Signal headline")],
    data: Annotated[dict, Field(description="Signal-specific data (amount, round, investors for funding; job_count for hiring)")],
    company_domain: Annotated[Optional[str], Field(description="Extracted domain if available")] = None,
    signal_date: Annotated[Optional[str], Field(description="ISO date YYYY-MM-DD")] = None,
    user_id: str = Depends(require_admin_user_id),
) -> Union[PendingSignalCreatedResult, PendingSignalDuplicateResult]:
    """
    Save a raw extracted signal to pending_signals table.

    Use this immediately after extraction, before company resolution.
    Enables fault tolerance — raw data is persisted before slow company lookup.
    Deduplication is based on (source, source_url).
    """
    result = await signals_manager.save_raw_signal(
        company_name=company_name,
        company_domain=company_domain,
        category=category,
        signal_type=signal_type,
        source=source,
        source_url=source_url,
        title=title,
        signal_date=signal_date,
        data=data,
    )

    if result is None:
        return PendingSignalDuplicateResult(existing_source_url=source_url)

    return PendingSignalCreatedResult(
        pending_signal_id=str(result["id"]),
        company_name=company_name,
        source=source,
    )


@mcp.tool
async def resolve_pending_signal(
    pending_signal_id: Annotated[str, Field(description="UUID of pending signal")],
    company_id: Annotated[str, Field(description="UUID of resolved company")],
    resolution_method: Annotated[ResolutionMethod, Field(description="How company was resolved")] = "search",
    promote: Annotated[bool, Field(description="Move to signals table (default True)")] = True,
    data: Annotated[Optional[dict], Field(description="Override/merge data (e.g., add new_job_ids after job discovery)")] = None,
    user_id: str = Depends(require_admin_user_id),
) -> ResolveResult:
    """
    Resolve a pending signal by linking to a company.

    1. Updates pending_signals record with company_id, resolved_at, resolution_method
    2. If promote=True (default): inserts into signals table (with company_id, marked as processed)
    3. If promote=False: leaves in pending_signals only (for manual review)

    Use data parameter to add job discovery results (new_job_ids, new_job_count)
    before promoting hiring signals.
    """
    result = await signals_manager.resolve_pending_signal(
        pending_signal_id=pending_signal_id,
        company_id=company_id,
        resolution_method=resolution_method,
        promote=promote,
        data=data,
    )

    return ResolveResult(
        resolved=result["resolved"],
        signal_id=result["signal_id"],
        pending_signal_id=result["pending_signal_id"],
        company_id=result["company_id"],
        promoted=result["promoted"],
    )


@mcp.tool
async def get_pending_signals(
    source: Annotated[Optional[str], Field(description="Filter by source")] = None,
    unresolved_only: Annotated[bool, Field(description="Only unresolved signals")] = True,
    limit: Annotated[int, Field(description="Max results", ge=1, le=500)] = 50,
    user_id: str = Depends(require_admin_user_id),
) -> PendingSignalListResult:
    """
    List pending signals awaiting resolution.

    Use to find signals that couldn't be auto-resolved and need manual linking.
    """
    pending = await signals_manager.get_pending_signals(
        source=source,
        unresolved_only=unresolved_only,
        limit=limit,
    )
    return PendingSignalListResult(pending_signals=pending, count=len(pending))


@mcp.tool
async def create_signal(
    company_id: Annotated[str, Field(description="UUID of the company")],
    company_name: Annotated[str, Field(description="Company name (stored on signal for display)")],
    category: Annotated[SignalCategory, Field(description="Signal category")],
    signal_type: Annotated[SignalType, Field(description="Signal type")],
    source: Annotated[str, Field(description="Source identifier (e.g., 'builtin_nyc')")],
    source_url: Annotated[str, Field(description="Full URL of the source article/page")],
    title: Annotated[str, Field(description="Signal headline")],
    signal_date: Annotated[str, Field(description="Signal date in ISO format YYYY-MM-DD")],
    data: Annotated[dict, Field(description="Signal-specific data payload")],
    company_domain: Annotated[Optional[str], Field(description="Company domain")] = None,
    user_id: str = Depends(require_admin_user_id),
) -> Union[SignalCreatedResult, SignalDuplicateResult]:
    """
    Create a signal directly in the signals table with automatic deduplication.

    Use this shortcut when company_id is already known (skips pending_signals).
    Deduplication is based on (source, source_url).

    For funding signals, data should contain:
    - amount: str (e.g., "$50M")
    - amount_raw: int (e.g., 50000000)
    - round: str (e.g., "Series B")
    - lead_investor: str (optional)
    - investors: list[str] (optional)

    For hiring signals, data should contain:
    - new_job_count: int
    - new_job_ids: list[str] (UUIDs of newly discovered jobs)
    - jobs: list[dict] (summary of new jobs)
    """
    result = await signals_manager.create_signal(
        company_id=company_id,
        company_name=company_name,
        company_domain=company_domain,
        category=category,
        signal_type=signal_type,
        source=source,
        source_url=source_url,
        title=title,
        signal_date=signal_date,
        data=data,
    )

    if result is None:
        return SignalDuplicateResult(existing_source_url=source_url)

    return SignalCreatedResult(
        signal_id=str(result["id"]),
        company_id=company_id,
        source=source,
        title=title,
    )
