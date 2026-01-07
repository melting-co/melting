"""Tools for the Hunt Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class SearchJobsByRoleInput(BaseModel):
    """Input schema for search_jobs_by_role tool"""
    keywords: List[str] = Field(
        description="Role keywords to search for (e.g., ['engineer', 'developer', 'software'])"
    )


class GetLeadershipInput(BaseModel):
    """Input schema for get_leadership tool"""
    function: Optional[str] = Field(
        default=None,
        description="Optional function to filter by (e.g., 'engineering', 'product')"
    )


class FindSimilarRolesInput(BaseModel):
    """Input schema for find_similar_roles tool"""
    keywords: List[str] = Field(
        description="Role keywords to search for (e.g., ['software', 'engineer', 'backend'])"
    )


class ReturnMatchedJobsInput(BaseModel):
    """Input schema for return_matched_jobs tool"""
    matches: List[Dict[str, Any]] = Field(
        description="List of matched jobs. Each must have 'job_id' (UUID), 'title' (string), and 'reason' (1-sentence explanation)"
    )


class ReturnMatchedContactsInput(BaseModel):
    """Input schema for return_matched_contacts tool"""
    matches: List[Dict[str, Any]] = Field(
        description="List of matched contacts. Each must have 'contact_id' (UUID), 'name' (string), 'title' (string), and 'reason' (1-sentence explanation)"
    )


# =============================================================================
# Tool Factory
# =============================================================================


def get_hunt_agent_tools(user_id: str, company_id: str) -> List:
    """
    Get all tools for the Hunt Agent.

    Tools are created as closures with user_id and company_id bound,
    so the agent doesn't need to pass these for every call.

    Args:
        user_id: User UUID
        company_id: Company UUID

    Returns:
        List of LangChain tools
    """

    @tool
    async def get_user_profile() -> Dict[str, Any]:
        """
        Get the current user's profile and preferences for matching context.

        Returns the user's professional profile including:
        - ai_profile: LLM-generated profile with summary, function, seniority, skills, goals, values, passions
        - job_preferences: Target titles, locations, salary requirements
        - first_name, last_name: User's name

        Returns:
            Dict with status and user profile/preferences data
        """
        from melting.core.users.user_manager import user_manager

        try:
            # Get full user context which includes ai_profile AND preferences
            user_context = await user_manager.get_user_context(user_id)

            ai_profile = user_context.get("ai_profile")
            if not ai_profile:
                return {
                    "status": "failed",
                    "message": "User has no profile. Please generate a profile first.",
                }

            # Extract job preferences for matching
            preferences = user_context.get("preferences") or {}
            job_prefs = preferences.get("job") or {}

            app_logger.info(f"[HUNT_AGENT] Retrieved user context for user {user_id}")

            return {
                "status": "success",
                "data": {
                    "first_name": user_context.get("first_name"),
                    "last_name": user_context.get("last_name"),
                    "ai_profile": ai_profile,
                    "job_preferences": job_prefs,
                },
                "message": "Retrieved user profile and preferences",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to get user profile: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve user profile",
            }

    @tool
    async def get_previous_matches() -> Dict[str, Any]:
        """
        Get previously matched jobs and contacts from this hunt session.

        Use this to:
        - Understand what was already found
        - Avoid suggesting duplicates
        - Reference previous matches when user asks follow-up questions

        Returns:
            Dict with job_matches and contact_matches arrays
        """
        from melting.core.hunt_manager import hunt_manager

        try:
            result = await hunt_manager.get_results(user_id, company_id)

            if not result:
                return {
                    "status": "success",
                    "data": {"job_matches": [], "contact_matches": []},
                    "message": "No previous matches found",
                }

            app_logger.info(
                f"[HUNT_AGENT] Retrieved previous matches for company {company_id}: "
                f"{len(result['job_matches'])} jobs, {len(result['contact_matches'])} contacts"
            )

            return {
                "status": "success",
                "data": {
                    "job_matches": result["job_matches"],
                    "contact_matches": result["contact_matches"],
                },
                "message": f"Found {len(result['job_matches'])} job matches and {len(result['contact_matches'])} contact matches",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to get previous matches: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve previous matches",
            }

    @tool
    async def get_company_jobs() -> Dict[str, Any]:
        """
        Get all jobs at the company.

        Use this to retrieve the full list of open positions.
        For better matching, prefer search_jobs_by_role with keywords from user's function.

        Returns:
            Dict with status, jobs list, and count
        """
        from melting.core.company import company_manager

        try:
            result = await company_manager.get_jobs(
                user_id=user_id,
                company_id=company_id,
            )

            app_logger.info(f"[HUNT_AGENT] Found {result['count']} jobs at company {company_id}")

            return {
                "status": "success",
                "data": {
                    "jobs": result["jobs"],
                    "count": result["count"],
                },
                "message": f"Found {result['count']} jobs at this company",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to get jobs: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve jobs from this company",
            }

    @tool(args_schema=SearchJobsByRoleInput)
    async def search_jobs_by_role(keywords: List[str]) -> Dict[str, Any]:
        """
        Search jobs at the company by role keywords.

        Use this to find jobs matching the user's function. For example, if user is
        an engineer, search with ["engineer", "developer", "software"].

        This is more efficient than getting all jobs when the company has many positions.

        Args:
            keywords: Role keywords to search for in job titles

        Returns:
            Dict with status, matching jobs list, and count
        """
        from melting.core.company import company_manager

        try:
            result = await company_manager.search_jobs_by_title(
                user_id=user_id,
                company_id=company_id,
                keywords=keywords,
            )

            app_logger.info(f"[HUNT_AGENT] Found {result['count']} jobs matching {keywords} at company {company_id}")

            return {
                "status": "success",
                "data": {
                    "jobs": result["jobs"],
                    "count": result["count"],
                },
                "message": f"Found {result['count']} jobs matching your role keywords",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to search jobs: {e}")
            return {
                "status": "failed",
                "message": "Failed to search jobs at this company",
            }

    @tool
    async def get_recruiters() -> Dict[str, Any]:
        """
        Get recruiters and talent acquisition contacts at the company.

        Use this to find people who handle hiring: recruiters, talent acquisition,
        sourcers, HR, and people ops.

        Returns:
            Dict with status and list of recruiter contacts
        """
        from melting.core.company import company_manager

        try:
            contacts = await company_manager.get_recruiters(company_id)

            app_logger.info(f"[HUNT_AGENT] Found {len(contacts)} recruiters at company {company_id}")

            return {
                "status": "success",
                "data": {
                    "contacts": contacts,
                    "count": len(contacts),
                },
                "message": f"Found {len(contacts)} recruiters/talent contacts",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to get recruiters: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve recruiters",
            }

    @tool(args_schema=GetLeadershipInput)
    async def get_leadership(function: Optional[str] = None) -> Dict[str, Any]:
        """
        Get leadership contacts (VPs, Directors, Managers) at the company.

        Optionally filter by function area to find leadership in the user's domain.

        Args:
            function: Optional function to filter by (e.g., 'engineering', 'product')

        Returns:
            Dict with status and list of leadership contacts
        """
        from melting.core.company import company_manager

        try:
            contacts = await company_manager.get_leadership(company_id, function)

            filter_msg = f" in {function}" if function else ""
            app_logger.info(f"[HUNT_AGENT] Found {len(contacts)} leadership{filter_msg} at company {company_id}")

            return {
                "status": "success",
                "data": {
                    "contacts": contacts,
                    "count": len(contacts),
                },
                "message": f"Found {len(contacts)} leadership contacts{filter_msg}",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to get leadership: {e}")
            return {
                "status": "failed",
                "message": "Failed to retrieve leadership contacts",
            }

    @tool(args_schema=FindSimilarRolesInput)
    async def search_contacts_by_title(keywords: List[str]) -> Dict[str, Any]:
        """
        Search contacts by title keywords.

        Use this to find contacts whose title contains any of the keywords.
        Works for ANY title - peers, executives, specific roles, etc.

        Examples:
        - Find CEO: ["ceo", "chief executive"]
        - Find Chief of Staff: ["chief of staff"]
        - Find engineers: ["engineer", "developer"]
        - Find founders: ["founder", "co-founder"]

        Args:
            keywords: Title keywords to search for

        Returns:
            Dict with status and list of matching contacts
        """
        from melting.core.company import company_manager

        try:
            contacts = await company_manager.find_similar_roles(company_id, keywords)

            app_logger.info(f"[HUNT_AGENT] Found {len(contacts)} contacts matching {keywords} at company {company_id}")

            return {
                "status": "success",
                "data": {
                    "contacts": contacts,
                    "count": len(contacts),
                },
                "message": f"Found {len(contacts)} contacts matching title keywords",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to search contacts by title: {e}")
            return {
                "status": "failed",
                "message": "Failed to search contacts by title",
            }

    @tool(args_schema=ReturnMatchedJobsInput)
    async def return_matched_jobs(matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Return and persist matched jobs with reasons.

        Call this once with all job matches after analyzing jobs.
        Each match should include:
        - job_id: UUID of the matched job
        - title: Job title (for display)
        - reason: 1-sentence explanation of why it matches

        Args:
            matches: List of job match dicts

        Returns:
            Dict with status and the matches
        """
        from melting.core.hunt_manager import hunt_manager

        try:
            # Persist each match to hunt_results
            for match in matches:
                await hunt_manager.add_job_match(user_id, company_id, match)

            app_logger.info(f"[HUNT_AGENT] Returning {len(matches)} matched jobs")

            return {
                "status": "success",
                "data": {
                    "matches": matches,
                    "count": len(matches),
                },
                "message": f"Found {len(matches)} matching jobs",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to save job matches: {e}")
            return {
                "status": "failed",
                "message": "Failed to save job matches",
            }

    @tool(args_schema=ReturnMatchedContactsInput)
    async def return_matched_contacts(matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Return and persist matched contacts with reasons.

        Call this once with all contact matches after gathering and filtering contacts.
        Each match should include:
        - contact_id: UUID of the recommended contact
        - name: Contact name (for display)
        - title: Contact title (for display)
        - reason: 1-sentence explanation of why to connect

        Args:
            matches: List of contact match dicts

        Returns:
            Dict with status and the matches
        """
        from melting.core.hunt_manager import hunt_manager

        try:
            # Persist each match to hunt_results
            for match in matches:
                await hunt_manager.add_contact_match(user_id, company_id, match)

            app_logger.info(f"[HUNT_AGENT] Returning {len(matches)} matched contacts")

            return {
                "status": "success",
                "data": {
                    "matches": matches,
                    "count": len(matches),
                },
                "message": f"Recommended {len(matches)} contacts",
            }

        except Exception as e:
            app_logger.error(f"[HUNT_AGENT] Failed to save contact matches: {e}")
            return {
                "status": "failed",
                "message": "Failed to save contact matches",
            }

    return [
        get_user_profile,
        get_previous_matches,
        get_company_jobs,
        search_jobs_by_role,
        get_recruiters,
        get_leadership,
        search_contacts_by_title,
        return_matched_jobs,
        return_matched_contacts,
    ]
