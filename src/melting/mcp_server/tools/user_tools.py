"""
MCP Tools for User Operations

Tools for user profile and settings.
"""

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.user_manager import user_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.user_responses import UserProfile


@mcp.tool
async def get_user_profile(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get the user's profile and preferences. Use this frequently!

    Call this tool whenever you need user context:
    - Matching jobs to user preferences (target_roles, locations, salary, etc.)
    - Writing personalized outreach (pitch, differentiators, tone)
    - Evaluating company fit (company_stages, company_sizes, industries)
    - Personalizing any communication (background, top_skills)

    This is lightweight (~500 tokens). Does NOT include resume text -
    use get_resume_text separately when you need the full resume.

    Returns:
        name, gmail_email, and profile dict with all structured fields
    """
    user_id = get_user_id(ctx)
    context = await user_manager.get_user_context(user_id)
    gmail_info = await user_manager.get_gmail_info(user_id)

    return UserProfile.from_context(
        first_name=context.get("first_name"),
        last_name=context.get("last_name"),
        gmail_email=gmail_info.gmail_email if gmail_info else None,
        profile=context.get("profile"),
    ).model_dump()


@mcp.tool
async def get_resume_text(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get the user's raw resume text.

    Use this during onboarding to extract skills, work history, and other
    profile data from the user's uploaded resume. This can be 2-5K tokens,
    so only call when you specifically need resume content.

    Returns:
        Dict with resume_text (str or None if no resume uploaded)
    """
    user_id = get_user_id(ctx)
    resume_text = await user_manager.get_resume_text(user_id)
    return {"resume_text": resume_text}


@mcp.tool
async def update_user_profile(
    updates: dict,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Update your profile with new information.

    Use this during onboarding or when the user wants to update preferences.
    Supports partial updates - only fields you provide will be changed.

    Args:
        updates: Dict of fields to update. Supported fields:

            WHO (identity):
            - background: str - 100-150 word career narrative (the arc/story)
            - work_history: list[dict] - Structured work experience. Each entry:
                - company: str - Company name
                - title: str - Job title
                - start_date: str - Start date (YYYY-MM or YYYY)
                - end_date: str | None - End date or None if current
                - highlights: list[str] - 2-4 key accomplishments
            - top_skills: list[str] - 5-10 prioritized skills
            - experience_years: int - Years of professional experience
            - seniority: str - (junior, mid, senior, staff, principal, director, vp, c-level)
            - function: str - Job function (free-form, e.g., "engineering", "product", "customer success")

            WHAT (targets):
            - target_roles: list[str] - Job titles you're targeting
            - min_salary: int - Minimum acceptable salary
            - remote_preference: str - (remote, hybrid, onsite, flexible)
            - locations: list[str] - Preferred locations
            - company_stages: list[str] - (pre-seed, seed, series_a, series_b, series_c, growth, public)
            - company_sizes: list[str] - (1-10, 11-50, 51-200, 201-1000, 1000+)
            - industries: list[str] - Industries of interest

            HOW (outreach):
            - pitch: str - 2-3 sentence elevator intro
            - differentiators: list[str] - 3-5 unique selling points
            - tone: str - (professional, casual, friendly)

            WHY (motivation):
            - goals: list[str] - What you want from next role
            - values: list[str] - What matters in a workplace

    Returns:
        Updated profile dict
    """
    user_id = get_user_id(ctx)
    updated_profile = await user_manager.update_profile(user_id, updates)
    return {"profile": updated_profile}
