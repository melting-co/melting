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


class GetCompanyProfileInput(BaseModel):
    """Input schema for get_company_profile tool"""
    company_id: str = Field(description="UUID of the company to get profile for")


class CreateOutreachStrategyInput(BaseModel):
    """Input schema for create_outreach_strategy tool"""
    company_id: str = Field(description="UUID of the company to create strategy for")
    target_role: Optional[str] = Field(
        default=None,
        description="Specific role the user is targeting (e.g., 'Senior Software Engineer')"
    )
    user_background: Optional[str] = Field(
        default=None,
        description="Brief background about the user for personalization"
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
async def find_contacts_tool(company_id: str) -> Dict[str, Any]:
    """
    Find contacts (employees) at a company.

    Use this tool when the user wants to:
    - Find people to network with
    - Identify hiring managers
    - Find recruiters at a company
    """
    from melting.core.contacts.contact_manager import contact_manager

    try:
        contacts = await contact_manager.get_company_contacts(company_id)

        if not contacts:
            return {
                "status": "success",
                "contacts": [],
                "count": 0,
                "message": "No contacts found at this company"
            }

        # Simplify contact data for agent
        simplified_contacts = [
            {
                "id": contact["id"],
                "name": f"{contact['first_name']} {contact['last_name']}",
                "title": contact.get("title"),
                "email": contact.get("email"),
                "linkedin_url": contact.get("linkedin_url"),
                "location": contact.get("location")
            }
            for contact in contacts
        ]

        return {
            "status": "success",
            "contacts": simplified_contacts,
            "count": len(simplified_contacts),
            "message": f"Found {len(simplified_contacts)} contact(s)"
        }

    except ValidationException:
        raise
    except Exception as e:
        app_logger.error(f"find_contacts_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to find contacts"}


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


@tool("create_outreach_strategy", args_schema=CreateOutreachStrategyInput)
async def create_outreach_strategy_tool(
    company_id: str,
    target_role: Optional[str] = None,
    user_background: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create a personalized outreach strategy for getting hired at a company.

    Use this tool when the user asks for:
    - Help with job search strategy
    - How to approach a company
    - Networking advice for a specific company
    - A plan to get hired

    This is a composite tool that gathers company info, jobs, and contacts
    to create a comprehensive strategy.
    """
    from melting.core.companies.company_manager import company_manager
    from melting.core.contacts.contact_manager import contact_manager
    from melting.core.jobs.job_manager import job_manager

    try:
        # Gather all relevant data
        company = await company_manager.get_company(company_id)

        jobs_result = await job_manager.search_jobs(
            company_id=company_id,
            title=target_role,
            is_active=True,
            limit=5
        )
        jobs = jobs_result["jobs"]

        contacts = await contact_manager.get_company_contacts(company_id)

        # Categorize contacts by potential relevance
        hiring_managers = [c for c in contacts if _is_hiring_manager(c.get("title", ""))]
        recruiters = [c for c in contacts if _is_recruiter(c.get("title", ""))]
        other_contacts = [c for c in contacts if c not in hiring_managers and c not in recruiters]

        strategy = {
            "company_name": company["name"],
            "company_summary": {
                "industry": company.get("industry"),
                "size": company.get("company_size"),
                "funding_stage": company.get("funding_stage"),
            },
            "matching_jobs": [
                {
                    "title": j["title"],
                    "location": j.get("location"),
                    "application_url": j.get("application_url")
                }
                for j in jobs[:3]
            ],
            "recommended_contacts": {
                "hiring_managers": [
                    {"name": f"{c['first_name']} {c['last_name']}", "title": c.get("title")}
                    for c in hiring_managers[:3]
                ],
                "recruiters": [
                    {"name": f"{c['first_name']} {c['last_name']}", "title": c.get("title")}
                    for c in recruiters[:3]
                ],
                "potential_peers": [
                    {"name": f"{c['first_name']} {c['last_name']}", "title": c.get("title")}
                    for c in other_contacts[:3]
                ]
            },
            "suggested_approach": _generate_approach_suggestions(
                company=company,
                jobs=jobs,
                has_contacts=bool(contacts),
                target_role=target_role
            )
        }

        return {
            "status": "success",
            "strategy": strategy,
            "message": f"Created outreach strategy for {company['name']}"
        }

    except ValidationException:
        raise
    except Exception as e:
        app_logger.error(f"create_outreach_strategy_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to create outreach strategy"}


# =============================================================================
# Helper Functions
# =============================================================================

def _is_hiring_manager(title: str) -> bool:
    """Check if title suggests a hiring manager role"""
    title_lower = title.lower() if title else ""
    manager_keywords = ["manager", "director", "lead", "head of", "vp", "chief"]
    return any(kw in title_lower for kw in manager_keywords)


def _is_recruiter(title: str) -> bool:
    """Check if title suggests a recruiter role"""
    title_lower = title.lower() if title else ""
    recruiter_keywords = ["recruiter", "talent", "hr", "human resources", "people ops"]
    return any(kw in title_lower for kw in recruiter_keywords)


def _generate_approach_suggestions(
    company: Dict,
    jobs: List[Dict],
    has_contacts: bool,
    target_role: Optional[str]
) -> List[str]:
    """Generate approach suggestions based on available data"""
    suggestions = []

    if jobs:
        suggestions.append(
            f"Apply directly to the {len(jobs)} open position(s) that match your criteria"
        )

    if has_contacts:
        suggestions.append(
            "Reach out to identified contacts for informational interviews before applying"
        )

    if company.get("technologies"):
        suggestions.append(
            f"Highlight experience with their tech stack: {', '.join(company['technologies'][:5])}"
        )

    if not has_contacts:
        suggestions.append(
            "Search LinkedIn for employees to connect with for informational interviews"
        )

    suggestions.append(
        "Research recent company news and mention relevant points in your outreach"
    )

    return suggestions


# =============================================================================
# Tool Registry
# =============================================================================

def get_company_expert_tools() -> List:
    """Get all tools for the company expert agent"""
    return [
        find_jobs_tool,
        find_contacts_tool,
        get_company_profile_tool,
        create_outreach_strategy_tool
    ]
