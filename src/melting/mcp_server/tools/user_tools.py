"""
MCP Tools for User Operations

Tools for user profile and settings.
"""

from typing import Annotated

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.user_manager import user_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.user_responses import (
    ProfileUpdateResult,
    ResumeTextResult,
    UserProfile,
)


@mcp.tool
async def get_user_profile(
    user_id: str = Depends(get_current_user_id),
) -> UserProfile:
    """
    Get user profile and preferences - call this frequently for personalization!

    ALWAYS call before:
    - Writing outreach emails (use pitch, differentiators, tone)
    - Evaluating job/company fit (target_roles, locations, salary, company_stages)
    - Any personalized communication (background, top_skills)

    Lightweight (~500 tokens). Use get_resume_text separately for full resume.
    """
    context = await user_manager.get_user_context(user_id)
    gmail_info = await user_manager.get_gmail_info(user_id)

    return UserProfile.from_context(
        first_name=context.get("first_name"),
        last_name=context.get("last_name"),
        gmail_email=gmail_info.gmail_email if gmail_info else None,
        phone_number=context.get("phone_number"),
        profile=context.get("profile"),
    )


@mcp.tool
async def get_resume_text(
    user_id: str = Depends(get_current_user_id),
) -> ResumeTextResult:
    """
    Get the user's raw resume text (2-5K tokens).

    Use during onboarding to extract skills, work history, and populate profile.
    Only call when you specifically need resume content - prefer get_user_profile
    for day-to-day personalization.
    """
    resume_text = await user_manager.get_resume_text(user_id)
    return ResumeTextResult(resume_text=resume_text)


@mcp.tool
async def update_user_profile(
    updates: Annotated[dict, Field(description="Dict of profile fields to update (see docstring for field list)")],
    user_id: str = Depends(get_current_user_id),
) -> ProfileUpdateResult:
    """
    Update user profile - use during onboarding or when user wants to change preferences.

    Supports partial updates - only provide fields you want to change.

    WHO (identity):
    - background: str - 100-150 word career narrative
    - work_history: list[dict] - Each with company, title, start_date, end_date, highlights
    - top_skills: list[str] - 5-10 prioritized skills
    - experience_years: int - Years of professional experience
    - seniority: str - junior, mid, senior, staff, principal, director, vp, c-level
    - function: str - Job function (e.g., "engineering", "product")

    WHAT (targets):
    - target_roles: list[str] - Job titles you're targeting
    - min_salary: int - Minimum acceptable salary
    - remote_preference: str - remote, hybrid, onsite, flexible
    - locations: list[str] - Preferred locations
    - company_stages: list[str] - pre-seed, seed, series_a, series_b, series_c, growth, public
    - company_sizes: list[str] - 1-10, 11-50, 51-200, 201-1000, 1000+
    - industries: list[str] - Industries of interest

    HOW (outreach):
    - pitch: str - 2-3 sentence elevator intro
    - differentiators: list[str] - 3-5 unique selling points
    - tone: str - professional, casual, friendly

    WHY (motivation):
    - goals: list[str] - What you want from next role
    - values: list[str] - What matters in a workplace

    APPLICATION DEFAULTS (demographic/compliance - for auto-filling job applications):
    - current_location: str - City/state where user lives (e.g., "New York, NY")
    - gender: str - male, female, non_binary, prefer_not_to_say, other
    - race_ethnicity: str - hispanic_latino, white, black_african_american, asian, native_american, pacific_islander, two_or_more, prefer_not_to_say
    - veteran_status: str - veteran, not_veteran, prefer_not_to_say
    - disability_status: str - yes, no, prefer_not_to_say
    - work_authorization: str - us_citizen, permanent_resident, require_sponsorship, have_visa, other
    - requires_sponsorship: bool - Whether you require visa sponsorship
    - over_18: bool - Whether you are over 18 years old
    """
    updated_profile = await user_manager.update_profile(user_id, updates)
    return ProfileUpdateResult(profile=updated_profile)
