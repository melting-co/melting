"""
MCP Tools for Company Operations

Tools for searching, tracking, and managing companies.
"""

from typing import Any, Dict, Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.company_manager import company_manager
from melting.core.company_tracking_manager import company_tracking_manager
from melting.core.exceptions import ValidationException
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.company_responses import (
    CompanyDetail,
    CompanySummary,
    CompanyTrackingResult,
    PursuitSummary,
    TrackedCompanySummary,
)
from melting.mcp_server.prompts import load_prompt
from melting.mcp_server.validation.validators import validate_research_report


@mcp.tool
async def search_companies(
    query: str,
    include_apollo: bool = False,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Search for companies by name.

    IMPORTANT - Follow this workflow:
    1. ALWAYS call with include_apollo=False first (the default)
    2. ONLY if no results are found, call again with include_apollo=True

    Apollo searches consume API credits, so only use when the company isn't
    already in our database. Most companies the user mentions will already exist.

    Args:
        query: Search query (company name or keywords)
        include_apollo: Set to True ONLY if first search returned no results

    Returns:
        List of matching companies with id, name, domain, industry, source
    """
    results = await company_manager.search(query, limit=20, include_apollo=include_apollo)
    summaries = [CompanySummary.from_search_result(r).model_dump() for r in results]
    return {"companies": summaries, "count": len(results)}


@mcp.tool
async def get_company(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get detailed information about a company.

    Args:
        company_id: UUID of the company

    Returns:
        Company details including enrichment data (funding, tech stack, etc.)
    """
    company = await company_manager.get(company_id)
    return CompanyDetail.from_company(company).model_dump()


@mcp.tool
async def create_company(
    domain: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Create a company by domain.

    If the company already exists, returns the existing record (no duplicate created).
    New companies are auto-enriched via Apollo.

    Args:
        domain: Company domain (e.g., "stripe.com")

    Returns:
        Company details
    """
    company = await company_manager.create(domain)
    return CompanySummary.from_company(company).model_dump()


@mcp.tool
async def update_company(
    company_id: str,
    action: str,
    interest_level: Optional[str] = None,
    notes: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Track, update, or untrack a company. Use the action parameter to specify the operation.

    Actions:
    - track: Add company to tracked list (interest_level defaults to "interested")
    - update: Update interest_level and/or notes
    - untrack: Remove company from tracked list

    Args:
        company_id: UUID of the company
        action: One of: track, update, untrack
        interest_level: For track/update - one of: interested, priority, paused, not_interested
        notes: For track/update - optional notes

    Returns:
        Updated tracking record (or success status for untrack)
    """
    user_id = get_user_id(ctx)

    if action == "track":
        result = await company_tracking_manager.track_company(
            user_id, company_id, interest_level or "interested", notes
        )
        message = "Company now tracked"
    elif action == "update":
        if interest_level:
            result = await company_tracking_manager.update_interest_level(
                user_id, company_id, interest_level
            )
        if notes is not None:
            result = await company_tracking_manager.update_notes(user_id, company_id, notes)
        if not interest_level and notes is None:
            result = await company_tracking_manager.get_tracked_company(user_id, company_id)
        message = "Company tracking updated"
    elif action == "untrack":
        removed = await company_tracking_manager.untrack_company(user_id, company_id)
        return {
            "success": removed,
            "message": "Company untracked" if removed else "Company was not tracked",
        }
    else:
        return {"error": f"Invalid action: {action}. Use track, update, or untrack"}

    return CompanyTrackingResult.from_tracking_response(result, message=message).model_dump()


@mcp.tool
async def get_tracked_companies(
    interest_level: Optional[str] = None,
    limit: int = 100,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    List your tracked companies.

    Args:
        interest_level: Filter by interest level (interested/priority/paused/not_interested)
        limit: Max number to return (default 100)

    Returns:
        List of tracked companies with tracking info and company details
    """
    user_id = get_user_id(ctx)
    companies = await company_tracking_manager.get_tracked_companies_with_stats(
        user_id, interest_level=interest_level, limit=limit
    )
    summaries = [TrackedCompanySummary.from_tracked_with_stats(c).model_dump() for c in companies]
    return {"companies": summaries, "count": len(companies)}


@mcp.tool
async def get_pursuit_status(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get your full pursuit status at a company.

    Aggregates data from tracked jobs and contacts to show overall progress.

    Args:
        company_id: UUID of the tracked company

    Returns:
        Pursuit status with job counts by status, contact counts by temperature
    """
    user_id = get_user_id(ctx)
    status = await company_tracking_manager.get_pursuit_status(user_id, company_id)
    return PursuitSummary.from_pursuit_status(status).model_dump()


# =============================================================================
# RESEARCH REPORTS
# =============================================================================


@mcp.tool
async def get_company_report(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get an existing research report for a company.

    IMPORTANT - Check this BEFORE generating a new report:
    - If a report exists, return it to the user - do NOT regenerate
    - Only use get_company_report_prompt if this returns no report AND
      the user explicitly wants a report generated

    Args:
        company_id: UUID of the company

    Returns:
        report: The research report data (or null if none exists)
        exists: Whether a report exists
        generated_at: When the report was generated (if exists)
    """
    company = await company_manager.get(company_id)
    report = await company_manager.get_research(company_id)

    if report:
        return {
            "exists": True,
            "generated_at": report.generated_at.isoformat(),
            "report": report.report,
            "company_name": company.name,
        }
    else:
        return {
            "exists": False,
            "report": None,
            "company_name": company.name,
            "hint": "No report exists. Use get_company_report_prompt to generate one if the user wants it.",
        }


@mcp.tool
async def get_company_report_prompt(
    company_id: Optional[str] = None,
    domain: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get a prompt template for generating a NEW company research report.

    IMPORTANT - Only use this tool when:
    1. get_company_report returned exists=False, OR
    2. The user EXPLICITLY asks to regenerate/update an existing report

    Do NOT generate reports proactively. Always check get_company_report first.

    The returned prompt should be executed by the LLM to generate the report.
    After generation, use save_company_report to store the result.

    Args:
        company_id: UUID of an existing company (preferred)
        domain: Company domain to look up or create (e.g., "stripe.com")

    Returns:
        prompt: The full prompt to execute
        company_id: The company UUID (for use with save_company_report)
        company_name: Company name for reference
    """
    if not company_id and not domain:
        raise ValidationException("Either company_id or domain is required")

    # Resolve company
    if company_id:
        company = await company_manager.get(company_id)
    else:
        company = await company_manager.create(domain)

    # Build existing_context from enrichment data
    existing_context = ""
    if company.enrichment:
        context_parts = ["## Existing Company Data (use as starting point)"]
        if company.enrichment.get("industry"):
            context_parts.append(f"- Industry: {company.enrichment['industry']}")
        if company.enrichment.get("estimated_num_employees"):
            context_parts.append(f"- Employee count: {company.enrichment['estimated_num_employees']}")
        if company.enrichment.get("founded_year"):
            context_parts.append(f"- Founded: {company.enrichment['founded_year']}")
        if len(context_parts) > 1:
            existing_context = "\n".join(context_parts)

    # Check for existing report
    existing_report = await company_manager.get_research(company.id)
    if existing_report:
        existing_context += f"\n\n## Previous Report\nA previous report exists (generated {existing_report.generated_at.strftime('%Y-%m-%d')}). You may update or expand upon it."

    # Load and hydrate prompt
    prompt = load_prompt(
        "company_research",
        company_name=company.name,
        domain=company.domain,
        company_id=company.id,
        existing_context=existing_context,
    )

    return {
        "prompt": prompt,
        "company_id": company.id,
        "company_name": company.name,
    }


@mcp.tool
async def save_company_report(
    company_id: str,
    report: Dict[str, Any],
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Save a generated research report for a company.

    Args:
        company_id: UUID of the company
        report: The generated report matching the expected schema

    Returns:
        success: Whether the report was saved
        company_id: The company UUID
    """
    # Validate report
    is_valid, errors = validate_research_report(report)
    if not is_valid:
        raise ValidationException(f"Invalid report: {', '.join(errors)}")

    # Save via manager
    await company_manager.save_research(company_id, report)

    return {
        "success": True,
        "company_id": company_id,
    }
