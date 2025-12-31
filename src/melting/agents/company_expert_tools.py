"""Tools for the Company Expert Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}

Error handling:
- ValidationException: Let bubble up (becomes HTTP 400)
- Other exceptions: Return structured response for agent to reason about
"""
from enum import Enum
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Enums for Structured Tool Inputs
# =============================================================================

class ContactSearchField(str, Enum):
    """Searchable fields for contact lookup"""
    NAME = "name"           # Searches first_name OR last_name
    TITLE = "title"         # Job title
    LOCATION = "location"   # City, state, country
    EMAIL = "email"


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


class FindContactsInput(BaseModel):
    """Input schema for find_contacts tool"""
    company_id: str = Field(description="UUID of the company to find contacts at")
    title_filter: Optional[str] = Field(
        default=None,
        description="Optional filter for job title (e.g., 'engineer', 'recruiter')"
    )


class EnrichContactsInput(BaseModel):
    """Input schema for enrich_contacts tool"""
    contact_ids: Optional[List[str]] = Field(
        default=None,
        description="List of contact IDs to enrich (max 10)"
    )
    contact_names: Optional[List[str]] = Field(
        default=None,
        description="List of contact names to enrich (e.g., 'John Smith'). Will lookup IDs automatically."
    )
    company_id: Optional[str] = Field(
        default=None,
        description="Company ID to search within when using contact_names (recommended for accuracy)"
    )


class GetCompanyProfileInput(BaseModel):
    """Input schema for get_company_profile tool"""
    company_id: str = Field(description="UUID of the company to get profile for")


class ContactSearchCriteria(BaseModel):
    """Single search criterion for contact lookup"""
    field: ContactSearchField = Field(
        description="The field to search. Use 'name' for searching by first or last name."
    )
    value: str = Field(
        description="The search value. Will be matched case-insensitively with partial matching."
    )
    exclude: bool = Field(
        default=False,
        description="Set to true for NOT conditions. Example: to find 'engineers but not managers', "
                    "use [{field: 'title', value: 'engineer'}, {field: 'title', value: 'manager', exclude: true}]"
    )


class SearchContactsInput(BaseModel):
    """Input schema for search_contacts tool"""
    company_id: str = Field(description="UUID of the company")
    criteria: List[ContactSearchCriteria] = Field(
        description="Search criteria list. All criteria are AND'd together. "
                    "Examples: "
                    "[{field: 'name', value: 'Ben'}] for 'Ben', "
                    "[{field: 'title', value: 'software engineer'}, {field: 'location', value: 'new york'}] "
                    "for 'software engineers in New York', "
                    "[{field: 'title', value: 'engineer'}, {field: 'title', value: 'manager', exclude: true}] "
                    "for 'engineers who aren't managers'"
    )
    limit: int = Field(default=10, ge=1, le=50, description="Maximum results to return (1-50)")


class DraftEmailInput(BaseModel):
    """Input schema for draft_email tool"""
    contact_id: str = Field(
        description="UUID of contact to email. Use search_contacts first to look up contact ID."
    )
    company_id: str = Field(
        description="UUID of the company"
    )
    subject: str = Field(
        description="Email subject line"
    )
    body: str = Field(
        description="Email body text. Write a complete, personalized email based on the context you have about "
                    "the user (from their profile/resume), the contact (from search results), and the company."
    )
    message_type: str = Field(
        description="Type of email: 'cold_outreach' (first contact), 'followup' (after applying/interview), "
                    "or 'thank_you' (post-interview)"
    )
    create_new: bool = Field(
        default=False,
        description="Controls draft creation vs revision behavior. "
                    "Set to TRUE when user asks to draft a NEW email (e.g., 'draft an email to Sarah', 'write a follow-up to Mike'). "
                    "Set to FALSE (default) when user asks to REVISE/EDIT an existing draft (e.g., 'make it shorter', 'add a line about X', 'change the tone'). "
                    "When FALSE, updates the most recent draft for this contact if one exists."
    )


class SendEmailInput(BaseModel):
    """Input schema for send_email tool"""
    draft_id: str = Field(
        description="UUID of the draft message to send. Get this from draft_email tool response."
    )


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


@tool("find_contacts", args_schema=FindContactsInput)
async def find_contacts_tool(
    company_id: str,
    title_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Find contacts (employees) at a company.

    This tool will automatically discover contacts via Apollo if none exist in the database.
    Returns basic info (name, title, LinkedIn). Use enrich_contacts to get emails.

    Use this tool when the user wants to:
    - Find people to network with
    - Identify hiring managers
    - Find recruiters at a company
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()
        result = await company_manager.get_contacts(
            user_id=user_id,
            company_id=company_id,
            title_filter=title_filter,
        )

        # If no contacts found, trigger discovery
        if result["count"] == 0:
            result = await company_manager.find_contacts(
                user_id=user_id,
                company_id=company_id,
                title_filter=title_filter,
            )

        # Simplify contact data for agent
        simplified_contacts = [
            {
                "id": c["id"],
                "name": f"{c['first_name']} {c['last_name']}",
                "title": c.get("title"),
                "linkedin_url": c.get("linkedin_url"),
                "location": c.get("location"),
                "has_email": bool(c.get("email")),
                "enriched": bool(c.get("enriched_at"))
            }
            for c in result["contacts"]
        ]

        return {
            "status": "success",
            "contacts": simplified_contacts,
            "count": len(simplified_contacts),
            "source": result.get("source"),
            "message": result.get("message")
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"find_contacts_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to find contacts"}


@tool("enrich_contacts", args_schema=EnrichContactsInput)
async def enrich_contacts_tool(
    contact_ids: Optional[List[str]] = None,
    contact_names: Optional[List[str]] = None,
    company_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Enrich contacts with email and phone from Apollo (costs 1 credit per contact).

    Use this after find_contacts to get contact details for outreach.
    Maximum 10 contacts per call.

    Can accept either contact_ids directly, or contact_names to look up.

    Use this tool when the user wants to:
    - Get email addresses for contacts
    - Get phone numbers for contacts
    - Prepare contacts for outreach
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()

        result = await company_manager.enrich_contacts_batch(
            user_id=user_id,
            contact_ids=contact_ids,
            contact_names=contact_names,
            company_id=company_id
        )

        # Simplify enriched contacts for agent
        enriched = [
            {
                "id": c["id"],
                "name": f"{c['first_name']} {c['last_name']}",
                "title": c.get("title"),
                "email": c.get("email"),
                "phone": c.get("phone"),
                "linkedin_url": c.get("linkedin_url")
            }
            for c in result["enriched"]
        ]

        return {
            "status": "success",
            "enriched": enriched,
            "credits_used": result["credits_used"],
            "message": result.get("message")
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"enrich_contacts_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to enrich contacts"}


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


@tool("search_contacts", args_schema=SearchContactsInput)
async def search_contacts_tool(
    company_id: str,
    criteria: List[ContactSearchCriteria],
    limit: int = 10
) -> Dict[str, Any]:
    """
    Search for contacts using structured criteria. Use this before drafting emails.

    ALWAYS use this tool first when the user mentions a contact by name, title,
    or any identifying characteristic. Do NOT assume you know the contact_id.

    Examples of translating user intent to criteria:
    - "Ben" → criteria=[{field: "name", value: "Ben"}]
    - "recruiters" → criteria=[{field: "title", value: "recruiter"}]
    - "engineers in SF" → criteria=[{field: "title", value: "engineer"}, {field: "location", value: "SF"}]
    - "hiring managers, not directors" → criteria=[{field: "title", value: "hiring manager"}, {field: "title", value: "director", exclude: true}]

    HANDLING RESULTS:
    - 0 results: Try broader search (e.g., just first name) or ask user to clarify
    - 1 result: Proceed with that contact
    - 2-5 results: Present options to user and ask which one(s) they mean
    - 6+ results: Ask user to narrow down (by location, seniority, team, etc.)
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()

        # Convert Pydantic models to dicts for the manager
        criteria_dicts = [
            {"field": c.field.value, "value": c.value, "exclude": c.exclude}
            for c in criteria
        ]

        results = await company_manager.search_contacts(
            user_id=user_id,
            company_id=company_id,
            criteria=criteria_dicts,
            limit=limit
        )

        # Simplify contact data for agent
        simplified_contacts = [
            {
                "id": c["id"],
                "name": f"{c['first_name']} {c['last_name']}",
                "first_name": c["first_name"],
                "last_name": c["last_name"],
                "title": c.get("title"),
                "email": c.get("email"),
                "location": c.get("location"),
                "linkedin_url": c.get("linkedin_url"),
                "relevance": c.get("relevance", 0)  # noqa: ignore principle linter  # Apollo API data
            }
            for c in results
        ]

        return {
            "status": "success",
            "contacts": simplified_contacts,
            "count": len(simplified_contacts),
            "has_more": len(simplified_contacts) == limit,
            "message": f"Found {len(simplified_contacts)} contact(s)"
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"search_contacts_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to search contacts"}


@tool("draft_email", args_schema=DraftEmailInput)
async def draft_email_tool(
    contact_id: str,
    company_id: str,
    subject: str,
    body: str,
    message_type: str,
    create_new: bool = False
) -> Dict[str, Any]:
    """
    Save an email draft to the Messages tab. You write the email content.

    PREREQUISITE: Use search_contacts to get contact_id first.

    WHEN TO USE:
    - User asks to draft/write/compose an email to someone
    - User asks to revise/edit/update an existing draft

    CREATE vs REVISE BEHAVIOR (controlled by create_new parameter):
    - create_new=True: Always creates a NEW draft (use for "draft an email to X")
    - create_new=False: Updates existing draft for this contact if one exists (use for "make it shorter", "add X")

    IMPORTANT: You must write the email content (subject and body) yourself based on:
    - User context (resume, skills, experience from their profile)
    - Contact info (name, title, from search results)
    - Company context (name, industry, what they do)
    - User's instructions (tone, what to emphasize, etc.)

    The draft is saved to the database and visible in the Messages tab.
    User can view, edit, copy, or delete drafts from there.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.outreach import email_service

    try:
        user_id = get_current_user_id()

        # Validate message_type
        valid_types = ["cold_outreach", "followup", "thank_you"]
        if message_type not in valid_types:
            return {
                "status": "failed",
                "message": f"Invalid message_type. Must be one of: {', '.join(valid_types)}"
            }

        result = await email_service.create_or_update_draft(
            user_id=user_id,
            company_id=company_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            message_type=message_type,
            create_new=create_new
        )

        draft = result["draft"]
        action = result["action"]

        return {
            "status": "success",
            "draft_id": draft["id"],
            "action": action,
            "to_email": draft["to_email"],
            "to_name": draft.get("to_name"),
            "message": f"Draft {action}. View it in the Messages tab."
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"draft_email_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to save draft"}


@tool("send_email", args_schema=SendEmailInput)
async def send_email_tool(draft_id: str) -> Dict[str, Any]:
    """
    Send an email via the user's connected Gmail account.

    REQUIRES HUMAN APPROVAL before execution.

    PREREQUISITE: Use draft_email first to create a draft. The user should
    review the draft in the Messages tab before asking to send it.

    WHEN TO USE:
    - User explicitly asks to send a draft email
    - User confirms they want to send after reviewing

    IMPORTANT:
    - This action cannot be undone - emails are sent immediately
    - The draft must exist and be in 'draft' status
    - Gmail must be connected
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.exceptions import ResourceNotFoundException
    from melting.core.outreach import email_service, outreach_manager

    try:
        user_id = get_current_user_id()

        # Get draft to retrieve email details for sending
        try:
            draft = await outreach_manager.get_message(user_id, draft_id)
        except ResourceNotFoundException:
            return {"status": "failed", "message": "Draft not found"}

        if draft["status"] != "draft":
            return {"status": "failed", "message": "Message is not a draft"}

        # Send via email_service (handles Gmail API + updates draft to sent)
        result = await email_service.send_email(
            user_id=user_id,
            to_email=draft["to_email"],
            subject=draft["subject"],
            body=draft["body_text"],
            contact_id=draft.get("contact_id"),
            company_id=draft.get("company_id"),
            draft_id=draft_id
        )

        # Handle sent_at - may be datetime or already a string
        sent_at = result.get("sent_at")
        if sent_at and hasattr(sent_at, "isoformat"):
            sent_at = sent_at.isoformat()

        return {
            "status": "success",
            "message_id": result["id"],
            "to_email": result["to_email"],
            "to_name": result.get("to_name"),
            "sent_at": sent_at,
            "message": f"Email sent successfully to {result['to_email']}"
        }

    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"send_email_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to send email"}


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
        find_contacts_tool,
        enrich_contacts_tool,
        get_company_profile_tool,
        get_company_research_tool,
        get_company_news_tool,
        search_contacts_tool,
        draft_email_tool,
        send_email_tool,
    ]
