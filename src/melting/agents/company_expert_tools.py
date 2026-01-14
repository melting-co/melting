"""Tools for the Company Expert Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}

Error handling:
- ValidationException: Let bubble up (becomes HTTP 400)
- Other exceptions: Return structured response for agent to reason about

The Company Expert Agent focuses on research and strategy:
- Company profiles and metadata
- AI-generated research reports
- Company news and blog articles
- Job listings at companies
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class FindJobsInput(BaseModel):
    """Input schema for find_jobs tool"""
    company_id: str = Field(description="UUID of the company to search jobs for")
    role_filter: Optional[str] = Field(
        default=None,
        description="Optional filter for job title (e.g., 'engineer', 'manager')"
    )
    limit: int = Field(default=10, description="Maximum number of jobs to return")


class GetCompanyProfileInput(BaseModel):
    """Input schema for get_company_profile tool"""
    company_id: str = Field(description="UUID of the company to get profile for")


class GetCompanyResearchInput(BaseModel):
    """Input schema for get_company_research tool"""
    company_id: str = Field(description="UUID of the company to get research for")
    sections: Optional[List[str]] = Field(
        default=None,
        description="Optional list of specific sections to return. If omitted, returns full report. "
                    "Available sections: executive_summary, key_facts, leadership, products_technology, "
                    "funding_investors, customers_use_cases, market_competition, culture, strategic_outlook, sources"
    )


class GetCompanyNewsInput(BaseModel):
    """Input schema for get_company_news tool"""
    company_id: str = Field(description="UUID of the company to get news for")
    limit: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of articles to return (1-50)"
    )


# =============================================================================
# Tool Implementations
# =============================================================================

@tool("find_jobs", args_schema=FindJobsInput)
async def find_jobs_tool(
    company_id: str,
    role_filter: Optional[str] = None,
    limit: int = 10
) -> Dict[str, Any]:
    """
    Find open job positions at a company.

    This tool checks cached jobs and may trigger job discovery if needed.

    Use this tool when the user asks about:
    - Job openings at a company
    - Available positions
    - Roles they can apply for

    HANDLING RESPONSE SOURCES:
    - source="in_progress": A scrape is running. Tell user jobs are being discovered.
    - source="queued": Scrape just queued. Tell user to check back shortly.
    - source="cache" with 0 jobs: No jobs yet. User can click 'Find Jobs' in UI.
    - source="cache" with jobs: Return the cached jobs.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()
        result = await company_manager.get_jobs(
            user_id=user_id,
            company_id=company_id,
            role_filter=role_filter
        )

        # If no jobs found, trigger discovery
        if result["count"] == 0:
            result = await company_manager.find_jobs(
                user_id=user_id,
                company_id=company_id,
                role_filter=role_filter,
            )

        jobs = result["jobs"]

        # Apply limit since get_jobs doesn't support it
        if len(jobs) > limit:
            jobs = jobs[:limit]

        # Simplify job data for agent
        simplified_jobs = [
            {
                "id": job["id"],
                "title": job["title"],
                "location": job.get("location") or "Not specified",
                "role_type": job.get("role_type"),
                "seniority_level": job.get("seniority_level"),
                "remote_policy": job.get("remote_policy"),
                "application_url": job.get("application_url")
            }
            for job in jobs
        ]

        source = result.get("source")
        message = result.get("message")

        # Enhance message for agent based on source
        if source == "in_progress":
            message = f"Jobs are being discovered. {message}"
        elif source == "queued":
            message = "Job discovery has been queued. Tell the user to check the Jobs tab in a moment."

        return {
            "status": "success",
            "jobs": simplified_jobs,
            "count": len(simplified_jobs),
            "source": source,
            "message": message
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"find_jobs_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to find jobs"}


@tool("get_company_profile", args_schema=GetCompanyProfileInput)
async def get_company_profile_tool(company_id: str) -> Dict[str, Any]:
    """
    Get detailed company profile information.

    Use this tool when the user asks about:
    - Company background
    - Industry and size
    - Funding and revenue
    - Company culture or description
    """
    from melting.core.company import company_manager

    try:
        company = await company_manager.get(company_id)

        profile = {
            "id": company["id"],
            "name": company["name"],
            "website": company.get("website"),
            "description": company.get("description"),
            "industry": company.get("industry"),
            "company_size": company.get("company_size"),
            "location": company.get("location"),
            "funding_stage": company.get("funding_stage"),
            "funding_total": company.get("funding_total"),
            "revenue": company.get("revenue"),
            "technologies": company.get("technologies", [])  # noqa: ignore principle linter  # optional array field
        }

        return {
            "status": "success",
            "profile": profile,
            "message": f"Retrieved profile for {company['name']}"
        }

    except ValidationException:
        raise
    except Exception as e:
        app_logger.error(f"get_company_profile_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to get company profile"}


@tool("get_company_research", args_schema=GetCompanyResearchInput)
async def get_company_research_tool(
    company_id: str,
    sections: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Get company research report with detailed information.

    This tool retrieves an AI-generated research report containing comprehensive
    company information gathered from web sources. Use this when answering
    questions about a company's background, leadership, funding, culture, etc.

    WHEN TO USE:
    - User asks about company funding, investors, funding rounds
    - User asks about leadership, founders, executives
    - User asks about company culture, values, work environment
    - User asks about products, technology stack, what they build
    - User asks about customers, use cases, case studies
    - User asks about competitors, market position
    - User wants a comprehensive overview of a company

    SECTIONS:
    - executive_summary: Brief 2-3 sentence overview
    - key_facts: Structured data (founded, HQ, team size, funding, industry)
    - leadership: Founder and executive backgrounds
    - products_technology: What they build, tech stack, differentiators
    - funding_investors: Funding history, rounds, investors
    - customers_use_cases: Notable customers, case studies
    - market_competition: Competitors, market positioning
    - culture: Company values, work environment
    - strategic_outlook: Growth plans, challenges, opportunities
    - sources: URLs used for research

    Use the sections parameter to request only what you need. For example:
    - Funding question → sections=["funding_investors", "key_facts"]
    - Culture question → sections=["culture"]
    - General overview → omit sections (returns full report)

    HANDLING RESPONSES:
    - has_report=true: Report is available, use the data
    - has_report=false: No report exists yet. Tell user they can generate one
      from the company page or ask you to research the company.
    - is_stale=true: Report exists but is older than 7 days. Data may be outdated.
    """
    from melting.core.company import company_manager

    try:
        result = await company_manager.get_research_report(company_id)

        report = result.get("report")
        has_report = report is not None

        if not has_report:
            return {
                "status": "success",
                "has_report": False,
                "message": "No research report exists for this company yet. "
                           "The user can generate one from the company page, "
                           "or you can offer to research the company for them."
            }

        # Filter to requested sections if specified
        if sections:
            valid_sections = {
                "executive_summary", "key_facts", "leadership", "products_technology",
                "funding_investors", "customers_use_cases", "market_competition",
                "culture", "strategic_outlook", "sources"
            }
            filtered_report = {}
            for section in sections:
                if section in valid_sections and section in report:
                    filtered_report[section] = report[section]
            report = filtered_report

        return {
            "status": "success",
            "has_report": True,
            "report": report,
            "generated_at": result["generated_at"],
            "is_stale": result["is_stale"],
            "message": "Research report retrieved successfully"
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"get_company_research_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to get company research"}


@tool("get_company_news", args_schema=GetCompanyNewsInput)
async def get_company_news_tool(
    company_id: str,
    limit: int = 10
) -> Dict[str, Any]:
    """
    Get recent news and blog articles from a company.

    This tool retrieves news articles discovered from the company's blog.
    Articles include titles, summaries, and publication dates.

    WHEN TO USE:
    - User asks about recent company news or announcements
    - User wants to know what the company has been up to lately
    - User asks about company blog posts or updates
    - User wants talking points for an interview or outreach

    HANDLING RESPONSES:
    - has_news=true: Articles are available, use them to answer
    - has_news=false with news_status="completed": Discovery ran but found nothing
    - has_news=false with news_status=None: No discovery has been run yet.
      Tell user they can discover news from the company page.
    - has_news=false with news_status="processing": Discovery is in progress.
      Tell user to check back shortly.
    """
    from melting.core.company import company_manager

    try:
        result = await company_manager.get_news(company_id, limit=limit)

        articles = result["articles"]
        has_news = len(articles) > 0

        # Simplify article data for agent
        simplified_articles = [
            {
                "title": a["title"],
                "url": a["url"],
                "summary": a.get("summary") or a.get("summary_raw"),
                "published_date": a.get("published_date"),
            }
            for a in articles
        ]

        if not has_news:
            news_status = result.get("news_status")
            if news_status == "processing":
                message = "News discovery is in progress. Check back shortly."
            elif news_status == "completed":
                message = "News discovery ran but no articles were found for this company."
            elif news_status == "failed":
                message = f"News discovery failed: {result['news_error']}"
            else:
                message = ("No news articles found. The user can discover news from the "
                           "company page by clicking 'Discover News'.")

            return {
                "status": "success",
                "has_news": False,
                "news_status": news_status,
                "message": message
            }

        return {
            "status": "success",
            "has_news": True,
            "articles": simplified_articles,
            "count": len(simplified_articles),
            "blog_url": result.get("blog_url"),
            "message": f"Found {len(simplified_articles)} news article(s)"
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"get_company_news_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to get company news"}


# =============================================================================
# Tool Registry
# =============================================================================

def get_company_expert_tools() -> List:
    """Get all tools for the company expert agent"""
    return [
        find_jobs_tool,
        get_company_profile_tool,
        get_company_research_tool,
        get_company_news_tool,
    ]
