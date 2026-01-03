"""Tools for the Contact Discovery Agent

Each tool wraps existing manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.auth.user_context import get_current_user_id
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class GetRecruitersInput(BaseModel):
    """Input schema for get_recruiters tool"""
    company_id: str = Field(description="UUID of the company")


class GetLeadershipInput(BaseModel):
    """Input schema for get_leadership tool"""
    company_id: str = Field(description="UUID of the company")
    function: Optional[str] = Field(
        default=None,
        description="Optional function to filter by (e.g., 'engineering', 'product')"
    )


class FindSimilarRolesInput(BaseModel):
    """Input schema for find_similar_roles tool"""
    company_id: str = Field(description="UUID of the company")
    keywords: List[str] = Field(
        description="Role keywords to search for (e.g., ['software', 'engineer', 'backend'])"
    )


class ReturnRecommendedContactsInput(BaseModel):
    """Input schema for return_recommended_contacts tool"""
    contacts: List[Dict[str, Any]] = Field(
        description="List of recommended contacts. Each must have 'contact_id' (UUID) and 'reason' (1-sentence explanation)"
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

        app_logger.info(f"[CONTACT_DISCOVERY] Retrieved profile for user {user_id}")

        return {
            "status": "success",
            "data": profile,
            "message": "Retrieved user profile",
        }

    except Exception as e:
        app_logger.error(f"[CONTACT_DISCOVERY] Failed to get user profile: {e}")
        return {
            "status": "failed",
            "message": "Failed to retrieve user profile",
        }


@tool(args_schema=GetRecruitersInput)
async def get_recruiters(company_id: str) -> Dict[str, Any]:
    """
    Get recruiters and talent acquisition contacts at a company.

    Use this to find people who handle hiring: recruiters, talent acquisition,
    sourcers, HR, and people ops.

    Args:
        company_id: UUID of the company

    Returns:
        Dict with status and list of recruiter contacts
    """
    from melting.core.company import company_manager

    try:
        contacts = await company_manager.get_recruiters(company_id)

        app_logger.info(f"[CONTACT_DISCOVERY] Found {len(contacts)} recruiters at company {company_id}")

        return {
            "status": "success",
            "data": {
                "contacts": contacts,
                "count": len(contacts),
            },
            "message": f"Found {len(contacts)} recruiters/talent contacts",
        }

    except Exception as e:
        app_logger.error(f"[CONTACT_DISCOVERY] Failed to get recruiters: {e}")
        return {
            "status": "failed",
            "message": "Failed to retrieve recruiters",
        }


@tool(args_schema=GetLeadershipInput)
async def get_leadership(company_id: str, function: Optional[str] = None) -> Dict[str, Any]:
    """
    Get leadership contacts (VPs, Directors, Managers) at a company.

    Optionally filter by function area to find leadership in the user's domain.

    Args:
        company_id: UUID of the company
        function: Optional function to filter by (e.g., 'engineering', 'product')

    Returns:
        Dict with status and list of leadership contacts
    """
    from melting.core.company import company_manager

    try:
        contacts = await company_manager.get_leadership(company_id, function)

        filter_msg = f" in {function}" if function else ""
        app_logger.info(f"[CONTACT_DISCOVERY] Found {len(contacts)} leadership{filter_msg} at company {company_id}")

        return {
            "status": "success",
            "data": {
                "contacts": contacts,
                "count": len(contacts),
            },
            "message": f"Found {len(contacts)} leadership contacts{filter_msg}",
        }

    except Exception as e:
        app_logger.error(f"[CONTACT_DISCOVERY] Failed to get leadership: {e}")
        return {
            "status": "failed",
            "message": "Failed to retrieve leadership contacts",
        }


@tool(args_schema=FindSimilarRolesInput)
async def find_similar_roles(company_id: str, keywords: List[str]) -> Dict[str, Any]:
    """
    Find contacts with similar roles based on keywords.

    Use this to find peers in the user's function area who might provide
    referrals or insights about working at the company.

    Args:
        company_id: UUID of the company
        keywords: Role keywords to search for (e.g., ['software', 'engineer'])

    Returns:
        Dict with status and list of matching contacts
    """
    from melting.core.company import company_manager

    try:
        contacts = await company_manager.find_similar_roles(company_id, keywords)

        app_logger.info(f"[CONTACT_DISCOVERY] Found {len(contacts)} contacts matching {keywords} at company {company_id}")

        return {
            "status": "success",
            "data": {
                "contacts": contacts,
                "count": len(contacts),
            },
            "message": f"Found {len(contacts)} contacts with similar roles",
        }

    except Exception as e:
        app_logger.error(f"[CONTACT_DISCOVERY] Failed to find similar roles: {e}")
        return {
            "status": "failed",
            "message": "Failed to find contacts with similar roles",
        }


@tool(args_schema=ReturnRecommendedContactsInput)
async def return_recommended_contacts(contacts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Return the recommended contacts with reasons.

    This is the final tool to call after gathering and filtering contacts.
    Each recommendation should include the contact_id and a 1-sentence reason
    explaining why this person would be valuable to connect with.

    Args:
        contacts: List of dicts, each with:
            - contact_id: UUID of the recommended contact
            - reason: 1-sentence explanation of why to connect

    Returns:
        Dict with status and the recommendations
    """
    app_logger.info(f"[CONTACT_DISCOVERY] Returning {len(contacts)} recommended contacts")

    return {
        "status": "success",
        "data": {
            "contacts": contacts,
            "count": len(contacts),
        },
        "message": f"Recommended {len(contacts)} contacts",
    }


# =============================================================================
# Tool Registry
# =============================================================================


def get_contact_discovery_tools() -> List:
    """Get all tools for the Contact Discovery Agent."""
    return [
        get_user_profile,
        get_recruiters,
        get_leadership,
        find_similar_roles,
        return_recommended_contacts,
    ]
