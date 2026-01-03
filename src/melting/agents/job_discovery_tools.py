"""Tools for the Job Discovery Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}
"""
from typing import Any, Dict, List

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.auth.user_context import get_current_user_id
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class GetUserProfileInput(BaseModel):
    """Input schema for get_user_profile tool"""
    pass  # No parameters - uses current user context


class GetCompanyJobsInput(BaseModel):
    """Input schema for get_company_jobs tool"""
    company_id: str = Field(description="UUID of the company to get jobs for")


class SearchJobsByRoleInput(BaseModel):
    """Input schema for search_jobs_by_role tool"""
    company_id: str = Field(description="UUID of the company to search")
    keywords: List[str] = Field(
        description="Role keywords to search for (e.g., ['engineer', 'developer', 'software'])"
    )


class ReturnMatchedJobsInput(BaseModel):
    """Input schema for return_matched_jobs tool"""
    matches: List[Dict[str, Any]] = Field(
        description="List of matched jobs. Each must have 'job_id' (UUID) and 'reason' (1-sentence explanation)"
    )


# =============================================================================
# Tools
# =============================================================================


@tool
async def get_user_profile() -> Dict[str, Any]:
    """
    Get the current user's profile for matching context.

    Returns the user's professional profile including:
    - summary: Professional narrative
    - function: Primary job function (engineering, product, etc.)
    - seniority: Current/target seniority level
    - skills: List of skills with proficiency levels
    - goals: Career goals
    - values: Work values and preferences
    - passions: Topics they're passionate about
    - preferred_stages: Company stage preferences (seed, series_a, etc.)
    - preferred_sizes: Company size preferences
    - min_salary: Minimum salary requirement
    - remote_preference: Remote work preference
    - locations: Preferred locations

    Returns:
        Dict with status and user profile data
    """
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        if not user_id:
            return {
                "status": "failed",
                "message": "No user context available",
            }

        profile = await user_manager.get_profile(user_id)

        if not profile:
            return {
                "status": "failed",
                "message": "User has no profile. Please generate a profile first.",
            }

        app_logger.info(f"[JOB_DISCOVERY] Retrieved profile for user {user_id}")

        return {
            "status": "success",
            "data": profile,
            "message": "Retrieved user profile",
        }

    except Exception as e:
        app_logger.error(f"[JOB_DISCOVERY] Failed to get user profile: {e}")
        return {
            "status": "failed",
            "message": "Failed to retrieve user profile",
        }


@tool(args_schema=GetCompanyJobsInput)
async def get_company_jobs(company_id: str) -> Dict[str, Any]:
    """
    Get all jobs at a company.

    Use this to retrieve the full list of open positions.
    For better matching, prefer search_jobs_by_role with keywords from user's function.

    Args:
        company_id: UUID of the company

    Returns:
        Dict with status, jobs list, and count
    """
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()
        result = await company_manager.get_jobs(
            user_id=user_id,
            company_id=company_id,
        )

        app_logger.info(f"[JOB_DISCOVERY] Found {result['count']} jobs at company {company_id}")

        return {
            "status": "success",
            "data": {
                "jobs": result["jobs"],
                "count": result["count"],
            },
            "message": f"Found {result['count']} jobs at this company",
        }

    except Exception as e:
        app_logger.error(f"[JOB_DISCOVERY] Failed to get jobs: {e}")
        return {
            "status": "failed",
            "message": "Failed to retrieve jobs from this company",
        }


@tool(args_schema=SearchJobsByRoleInput)
async def search_jobs_by_role(company_id: str, keywords: List[str]) -> Dict[str, Any]:
    """
    Search jobs at a company by role keywords.

    Use this to find jobs matching the user's function. For example, if user is
    an engineer, search with ["engineer", "developer", "software"].

    This is more efficient than getting all jobs when the company has many positions.

    Args:
        company_id: UUID of the company
        keywords: Role keywords to search for in job titles

    Returns:
        Dict with status, matching jobs list, and count
    """
    from melting.core.company import company_manager

    try:
        user_id = get_current_user_id()
        result = await company_manager.search_jobs_by_title(
            user_id=user_id,
            company_id=company_id,
            keywords=keywords,
        )

        app_logger.info(f"[JOB_DISCOVERY] Found {result['count']} jobs matching {keywords} at company {company_id}")

        return {
            "status": "success",
            "data": {
                "jobs": result["jobs"],
                "count": result["count"],
            },
            "message": f"Found {result['count']} jobs matching your role keywords",
        }

    except Exception as e:
        app_logger.error(f"[JOB_DISCOVERY] Failed to search jobs: {e}")
        return {
            "status": "failed",
            "message": "Failed to search jobs at this company",
        }


@tool(args_schema=ReturnMatchedJobsInput)
async def return_matched_jobs(matches: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Return the matched jobs with reasons.

    This is the final tool to call after analyzing jobs.
    Each match should include the job_id and a 1-sentence reason
    explaining why this job matches the user's profile.

    Args:
        matches: List of dicts, each with:
            - job_id: UUID of the matched job
            - reason: 1-sentence explanation of why it matches

    Returns:
        Dict with status and the matches
    """
    app_logger.info(f"[JOB_DISCOVERY] Returning {len(matches)} matched jobs")

    return {
        "status": "success",
        "data": {
            "matches": matches,
            "count": len(matches),
        },
        "message": f"Found {len(matches)} matching jobs",
    }


# =============================================================================
# Tool Registry
# =============================================================================


def get_job_discovery_tools() -> List:
    """Get all tools for the Job Discovery Agent."""
    return [
        get_user_profile,
        search_jobs_by_role,
        get_company_jobs,
        return_matched_jobs,
    ]
