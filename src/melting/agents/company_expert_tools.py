"""Tools for the Company Expert Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}

Error handling:
- ValidationException: Let bubble up (becomes HTTP 400)
- Other exceptions: Return structured response for agent to reason about
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException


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
    limit: int = Field(default=50, description="Maximum number of contacts to return")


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

    This tool will automatically discover and scrape jobs if none exist in the database.

    Use this tool when the user asks about:
    - Job openings at a company
    - Available positions
    - Roles they can apply for
    """
    from melting.core.jobs.job_manager import job_manager

    try:
        result = await job_manager.find_jobs_for_company(
            company_id=company_id,
            role_filter=role_filter,
            limit=limit
        )

        jobs = result["jobs"]

        # Simplify job data for agent
        simplified_jobs = [
            {
                "id": job["id"],
                "title": job["title"],
                "location": job.get("location", "Not specified"),
                "role_type": job.get("role_type"),
                "seniority_level": job.get("seniority_level"),
                "remote_policy": job.get("remote_policy"),
                "application_url": job.get("application_url")
            }
            for job in jobs
        ]

        return {
            "status": "success",
            "jobs": simplified_jobs,
            "count": len(simplified_jobs),
            "source": result.get("source"),
            "message": result.get("message", f"Found {len(simplified_jobs)} open position(s)")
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
    limit: int = 50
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
    from melting.core.contacts.contact_manager import contact_manager

    try:
        result = await contact_manager.find_contacts_for_company(
            company_id=company_id,
            title_filter=title_filter,
            limit=limit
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
    from melting.core.contacts.contact_manager import contact_manager

    try:
        user_id = get_current_user_id()

        result = await contact_manager.enrich_contacts_for_company(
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
            "credits_used": result.get("credits_used", 0),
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
    from melting.core.companies.company_manager import company_manager

    try:
        company = await company_manager.get_company(company_id)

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
            "technologies": company.get("technologies", [])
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
    ]
