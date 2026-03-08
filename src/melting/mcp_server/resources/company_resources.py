"""
MCP Resources for Company Data

Read-only resources for company information, jobs, and contacts.
"""

import json

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.company_manager import company_manager
from melting.core.company_tracking_manager import company_tracking_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.company_responses import (
    CompanyDetail,
    PursuitSummary,
    TrackedCompanySummary,
)
from melting.mcp_server.models.contact_responses import ContactSummary
from melting.mcp_server.models.job_responses import JobSummary


@mcp.resource("company://{company_id}")
async def get_company_resource(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Detailed company information including research report.

    The research report contains rich context for personalizing messages:
    - executive_summary: What the company does
    - products_technology: Tech stack and differentiators
    - culture: Values and work environment
    - strategic_outlook: Recent news and direction
    - customers_use_cases: Their market and customers
    """
    company = await company_manager.get(company_id)
    research = await company_manager.get_research(company_id)

    result = CompanyDetail.from_company(company).model_dump()
    if research:
        result["research_report"] = research.report
        result["research_generated_at"] = research.generated_at.isoformat()

    return json.dumps(result)


@mcp.resource("company://{company_id}/jobs")
async def get_company_jobs_resource(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Jobs discovered at a company.

    Returns jobs from the company's career page that have been discovered via scraping.
    These are the available positions that can be tracked.
    """
    company = await company_manager.get(company_id)
    company_name = company.name if company else "Unknown Company"

    jobs = await company_manager.get_jobs(
        company_id=company_id,
        active_only=True,
        limit=100,
    )
    summaries = [JobSummary.from_job(j, company_name).model_dump() for j in jobs]

    return json.dumps({"jobs": summaries, "count": len(summaries)})


@mcp.resource("company://{company_id}/contacts")
async def get_company_contacts_resource(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Contacts discovered at a company.

    Returns contacts from Apollo enrichment or manual entry.
    These are the people that can be tracked for outreach.
    """
    company = await company_manager.get(company_id)
    company_name = company.name if company else "Unknown Company"

    contacts = await company_manager.get_contacts(
        company_id=company_id,
        limit=100,
    )
    summaries = [ContactSummary.from_contact(c, company_name).model_dump() for c in contacts]

    return json.dumps({"contacts": summaries, "count": len(summaries)})


@mcp.resource("company://{company_id}/pursuit")
async def get_company_pursuit_resource(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Pursuit status at a company.

    Aggregates data from tracked jobs and contacts to show overall progress.
    Includes job counts by status and contact counts by temperature.
    """
    user_id = get_current_user_id()
    status = await company_tracking_manager.get_pursuit_status(user_id, company_id)
    result = PursuitSummary.from_pursuit_status(status)

    return json.dumps(result.model_dump())


@mcp.resource("companies://tracked")
async def get_tracked_companies_resource(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    User's tracked companies list.

    Returns all companies the user is tracking with interest level, notes, and stats.
    """
    user_id = get_current_user_id()
    companies = await company_tracking_manager.get_tracked_companies_with_stats(
        user_id, limit=100
    )
    summaries = [TrackedCompanySummary.from_tracked_with_stats(c).model_dump() for c in companies]

    return json.dumps({"companies": summaries, "count": len(summaries)})
