"""
MCP Tools for Company Operations

Tools for searching, tracking, and managing companies.
"""

from datetime import datetime
from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.company_manager import company_manager
from melting.core.company_tracking_manager import company_tracking_manager
from melting.core.exceptions import ValidationException
from melting.core.models.mcp_responses import (
    CompanyDetail,
    CompanyErrorResult,
    CompanyListResult,
    CompanyReportResult,
    CompanySummary,
    CompanyTrackingResult,
    CompanyUntrackResult,
    CulturePageContent,
    CulturePagesResult,
    NewsArticleSummary,
    NewsListResult,
    PursuitSummary,
    ReportPromptResult,
    SaveCultureReviewResult,
    SaveNewsTldrResult,
    SaveReportResult,
    TrackedCompanyListResult,
    TrackedCompanySummary,
)
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.prompts import load_prompt
from melting.mcp_server.validation.validators import (
    validate_culture_review,
    validate_research_report,
)

# Type aliases for common Literal types
CompanyAction = Literal["track", "update", "untrack"]
InterestLevel = Literal["interested", "priority", "paused", "not_interested"]


@mcp.tool
async def search_companies(
    query: Annotated[str, Field(description="Company name or keywords")],
    include_apollo: Annotated[bool, Field(description="Search Apollo API (uses credits)")] = False,
) -> CompanyListResult:
    """
    Search for companies by name.

    IMPORTANT - Follow this workflow:
    1. ALWAYS call with include_apollo=False first (the default)
    2. ONLY if no results are found, call again with include_apollo=True

    Apollo searches consume API credits, so only use when the company isn't
    already in our database. Most companies the user mentions will already exist.

    Apollo results have source="apollo" and include a domain field. To track an
    Apollo result, pass the domain to update_company(domain=..., action="track")
    which auto-creates the company.
    """
    results = await company_manager.search(query, limit=20, include_apollo=include_apollo)
    summaries = [CompanySummary.from_search_result(r) for r in results]
    return CompanyListResult(companies=summaries, count=len(results))


@mcp.tool
async def get_company(
    company_id: Annotated[str, Field(description="UUID of the company")],
) -> CompanyDetail:
    """Get detailed information about a company including enrichment data (funding, tech stack, etc.)."""
    company = await company_manager.get(company_id)
    return CompanyDetail.from_company(company)


@mcp.tool
async def create_company(
    domain: Annotated[str, Field(description="Company domain (e.g., 'stripe.com')")],
    user_id: str = Depends(get_current_user_id),
) -> CompanySummary:
    """
    Create a company by domain.

    If the company already exists, returns the existing record (no duplicate created).
    New companies are auto-enriched via Apollo.
    """
    company = await company_manager.create(domain, user_id=user_id)
    return CompanySummary.from_company(company)


@mcp.tool
async def update_company(
    company_id: Annotated[Optional[str], Field(description="UUID of the company (use for existing companies)")] = None,
    domain: Annotated[Optional[str], Field(description="Company domain for auto-create (use for Apollo search results)")] = None,
    action: Annotated[CompanyAction, Field(description="Operation to perform")] = "track",
    interest_level: Annotated[Optional[InterestLevel], Field(description="Interest level for track/update")] = None,
    notes: Annotated[Optional[str], Field(description="Notes about this company")] = None,
    career_page_url: Annotated[Optional[str], Field(description="Primary careers page URL (must be HTTPS)")] = None,
    alternative_sources: Annotated[Optional[List[str]], Field(description="Fallback URLs if primary fails")] = None,
    user_id: str = Depends(get_current_user_id),
) -> Union[CompanyTrackingResult, CompanyUntrackResult, CompanyErrorResult]:
    """
    Track, update, or untrack a company.

    Company resolution:
    - company_id: Use for companies already in the database (from local search results)
    - domain: Use for Apollo search results — auto-creates the company if needed
    - If both provided, company_id takes precedence

    Actions:
    - track: Add company to tracked list (interest_level defaults to "interested")
    - update: Update interest_level and/or notes
    - untrack: Remove company from tracked list

    Interest levels:
    - interested: General interest
    - priority: High priority target
    - paused: Temporarily not pursuing
    - not_interested: No longer interested

    Career page URLs (for job discovery):
    - career_page_url: Primary URL. Prefer in order:
      1. ATS URLs: jobs.ashbyhq.com/*, boards.greenhouse.io/*, jobs.lever.co/*,
         *.avature.net, *.myworkdayjobs.com, *.dover.com,
         welcometothejungle.com/en/companies/*
      2. Company subdomain: careers.company.com, jobs.company.com
      3. Company path: company.com/careers (often just a landing page)
    - alternative_sources: 1-2 fallback URLs if primary fails.
    - Never use: LinkedIn, Indeed, Glassdoor, ZipRecruiter.
    """
    if company_id:
        pass
    elif domain:
        company = await company_manager.create(domain, user_id=user_id)
        company_id = company.id
    else:
        raise ValidationException("Either company_id or domain is required")

    if career_page_url or alternative_sources:
        updates: Dict[str, Any] = {}
        if career_page_url:
            updates["career_page_url"] = career_page_url
        if alternative_sources:
            updates["alternative_sources"] = alternative_sources
        await company_manager.update(company_id, **updates)

    if action == "track":
        result = await company_tracking_manager.track_company(
            user_id, company_id, interest_level or "interested", notes
        )
        message = "Company now tracked"
    elif action == "update":
        if interest_level or notes is not None:
            result = await company_tracking_manager.update_tracking(
                user_id, company_id, interest_level=interest_level, notes=notes
            )
        else:
            result = await company_tracking_manager.get_tracked_company(user_id, company_id)
        message = "Company tracking updated"
    elif action == "untrack":
        removed = await company_tracking_manager.untrack_company(user_id, company_id)
        return CompanyUntrackResult(
            success=removed,
            message="Company untracked" if removed else "Company was not tracked",
        )
    else:
        return CompanyErrorResult(error=f"Invalid action: {action}. Use track, update, or untrack")

    return CompanyTrackingResult.from_tracking(result, message=message)


@mcp.tool
async def get_tracked_companies(
    interest_level: Annotated[Optional[InterestLevel], Field(description="Filter by interest level")] = None,
    limit: Annotated[int, Field(description="Max companies to return", ge=1, le=500)] = 100,
    user_id: str = Depends(get_current_user_id),
) -> TrackedCompanyListResult:
    """List your tracked companies with tracking info and company details."""
    companies = await company_tracking_manager.get_tracked_companies_with_stats(
        user_id, interest_level=interest_level, limit=limit
    )
    summaries = [TrackedCompanySummary.from_tracked_with_stats(c) for c in companies]
    return TrackedCompanyListResult(companies=summaries, count=len(companies))


@mcp.tool
async def get_pursuit_status(
    company_id: Annotated[str, Field(description="UUID of the tracked company")],
    user_id: str = Depends(get_current_user_id),
) -> PursuitSummary:
    """
    Get your full pursuit status at a company.

    Aggregates data from tracked jobs and contacts to show overall progress
    with job counts by status and contact counts by temperature.
    """
    status = await company_tracking_manager.get_pursuit_status(user_id, company_id)
    return PursuitSummary.from_pursuit_status(status)


# =============================================================================
# RESEARCH REPORTS
# =============================================================================


@mcp.tool
async def get_company_report(
    company_id: Annotated[str, Field(description="UUID of the company")],
) -> CompanyReportResult:
    """
    Get an existing research report for a company.

    IMPORTANT - Check this BEFORE generating a new report:
    - If a report exists, return it to the user - do NOT regenerate
    - Only use get_company_report_prompt if this returns no report AND
      the user explicitly wants a report generated
    """
    company = await company_manager.get(company_id)
    report = await company_manager.get_research(company_id)

    if report:
        return CompanyReportResult(
            exists=True,
            generated_at=report.generated_at.isoformat(),
            report=report.report,
            company_name=company.name,
        )
    else:
        return CompanyReportResult(
            exists=False,
            report=None,
            company_name=company.name,
            hint="No report exists. Use get_company_report_prompt to generate one if the user wants it.",
        )


@mcp.tool
async def get_company_report_prompt(
    company_id: Annotated[Optional[str], Field(description="UUID of an existing company (preferred)")] = None,
    domain: Annotated[Optional[str], Field(description="Company domain to look up or create")] = None,
    user_id: str = Depends(get_current_user_id),
) -> ReportPromptResult:
    """
    Get a prompt template for generating a NEW company research report.

    IMPORTANT - Only use this tool when:
    1. get_company_report returned exists=False, OR
    2. The user EXPLICITLY asks to regenerate/update an existing report

    Do NOT generate reports proactively. Always check get_company_report first.

    The returned prompt should be executed by the LLM to generate the report.
    After generation, use save_company_report to store the result.
    """
    if not company_id and not domain:
        raise ValidationException("Either company_id or domain is required")

    # Resolve company
    if company_id:
        company = await company_manager.get(company_id)
    else:
        company = await company_manager.create(domain, user_id=user_id)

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

    return ReportPromptResult(
        prompt=prompt,
        company_id=company.id,
        company_name=company.name,
    )


@mcp.tool
async def save_company_report(
    company_id: Annotated[str, Field(description="UUID of the company")],
    report: Annotated[Dict[str, Any], Field(description="The generated report matching expected schema")],
) -> SaveReportResult:
    """Save a generated research report for a company."""
    # Validate report
    is_valid, errors = validate_research_report(report)
    if not is_valid:
        raise ValidationException(f"Invalid report: {', '.join(errors)}")

    # Save via manager
    await company_manager.save_research(company_id, report)

    return SaveReportResult(
        success=True,
        company_id=company_id,
    )


@mcp.tool
async def get_culture_pages(
    company_id: Annotated[str, Field(description="UUID of the company")],
) -> CulturePagesResult:
    """
    Get scraped culture pages for a company.

    Returns raw page content from the company's careers, about, and culture pages.
    Use this to read the source material, then call save_culture_review with your analysis.
    If status is 'queued' or 'processing', pages are still being fetched — try again shortly.
    If no pages exist, suggest the user trigger a scrape via the UI.
    """
    from melting.core.culture_manager import culture_manager

    company = await company_manager.get(company_id)

    scraped_data = await culture_manager.get_scraped_content(company_id)
    has_review = await culture_manager.get_review(company_id) is not None

    if not scraped_data:
        status = company.culture_review_status
        if status in ("queued", "processing"):
            hint = "Pages are being fetched. Try again shortly."
        else:
            hint = "No pages scraped yet. Trigger a culture scrape first."
        return CulturePagesResult(
            company_id=company_id,
            company_name=company.name,
            status=status,
            has_existing_review=has_review,
            hint=hint,
        )

    content = scraped_data["content"]
    pages = [
        CulturePageContent(source=p["source"], url=p["url"], content=p["content"])
        for p in content["pages"]
    ]

    return CulturePagesResult(
        company_id=company_id,
        company_name=company.name,
        status=scraped_data["status"],
        pages=pages,
        scraped_at=content.get("scraped_at"),
        has_existing_review=has_review,
    )


@mcp.tool
async def save_culture_review(
    company_id: Annotated[str, Field(description="UUID of the company")],
    review: Annotated[Dict[str, Any], Field(description="Culture review with vibe_tags, summary, pros, cons, confidence_score")],
) -> SaveCultureReviewResult:
    """
    Save a culture review for a company.

    The review should contain:
    - vibe_tags: list of 3-6 culture tags (e.g. "remote-friendly", "fast-paced")
    - summary: 2-3 paragraph overview of the company culture
    - pros: list of 3-5 positive aspects
    - cons: list of 2-4 concerns or trade-offs
    - confidence_score: float 0.0-1.0 based on source quality
    - sources_used: list of source labels (e.g. ["careers_page", "about_page"])
    - source_urls: list of URLs that were analyzed
    """
    from melting.core.culture_manager import culture_manager

    is_valid, errors = validate_culture_review(review)
    if not is_valid:
        raise ValidationException(f"Invalid culture review: {', '.join(errors)}")

    await culture_manager.save_review(company_id, review)

    return SaveCultureReviewResult(
        success=True,
        company_id=company_id,
    )


# =============================================================================
# NEWS / TLDR TOOLS
# =============================================================================


@mcp.tool
async def get_company_news(
    company_id: Annotated[str, Field(description="UUID of the company")],
    limit: Annotated[int, Field(description="Max articles to return", ge=1, le=50)] = 10,
) -> NewsListResult:
    """
    Get saved news articles for a company.

    Use this to check what news has already been saved before generating new TLDRs.
    Returns articles ordered by published date (most recent first).
    """
    articles = await company_manager.get_news(company_id, limit=limit)
    summaries = [NewsArticleSummary.from_news_article(a) for a in articles]
    return NewsListResult(
        articles=summaries,
        count=len(summaries),
        company_id=company_id,
    )


@mcp.tool
async def save_news_tldr(
    company_id: Annotated[str, Field(description="UUID of the company")],
    article_url: Annotated[str, Field(description="URL of the article")],
    headline: Annotated[str, Field(description="Article headline/title")],
    tldr: Annotated[str, Field(description="2-3 sentence summary of the article")],
    published_date: Annotated[Optional[str], Field(description="Publication date in ISO format (YYYY-MM-DD)")] = None,
) -> SaveNewsTldrResult:
    """
    Save a news article TLDR for a company.

    Use this after reading/summarizing articles from a company's blog or news page.
    The TLDR should be a concise 2-3 sentence summary of the article's key points.

    If an article with the same URL already exists, it will be updated with the new data.
    """
    parsed_date = None
    if published_date:
        parsed_date = datetime.fromisoformat(published_date)

    article = await company_manager.save_news_article(
        company_id=company_id,
        article_url=article_url,
        headline=headline,
        tldr=tldr,
        published_date=parsed_date,
    )

    return SaveNewsTldrResult(
        success=True,
        article_id=article.id,
        company_id=company_id,
        article_url=article_url,
    )
