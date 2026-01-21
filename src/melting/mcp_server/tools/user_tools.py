"""
MCP Tools for User Operations

Tools for user profile, dashboard stats, and activity feeds.
"""

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.job_tracking_manager import job_tracking_manager
from melting.core.user_manager import user_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.user_responses import (
    ContactActivitySummary,
    JobActivitySummary,
    PipelineStats,
    ProfileStatusResult,
    UserProfile,
)

# =============================================================================
# PROFILE TOOLS
# =============================================================================


@mcp.tool
async def get_user_profile(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get your user profile and context.

    Returns your name, profile settings, preferences, and resume info.

    Returns:
        User context including name, profile, gmail_email, resume info
    """
    user_id = get_user_id(ctx)
    context = await user_manager.get_user_context(user_id)
    resume_info = await user_manager.get_resume_info(user_id)
    gmail_info = await user_manager.get_gmail_info(user_id)

    return UserProfile.from_context(
        first_name=context.get("first_name"),
        last_name=context.get("last_name"),
        gmail_email=gmail_info.gmail_email if gmail_info else None,
        has_resume=resume_info is not None,
        resume_filename=resume_info.file_name if resume_info else None,
        profile=context.get("profile"),
    ).model_dump()


@mcp.tool
async def get_profile_status(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Check your profile completeness.

    Shows which fields are complete and which are missing for full functionality.

    Returns:
        Profile completion status with list of missing fields
    """
    user_id = get_user_id(ctx)
    status = await user_manager.get_profile_status(user_id)
    return ProfileStatusResult.from_domain(status).model_dump()


# =============================================================================
# DASHBOARD / STATS TOOLS
# =============================================================================


@mcp.tool
async def get_job_pipeline_stats(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get your job pipeline statistics.

    Shows counts of jobs by status (saved, applied, interviewing, offer, rejected, withdrawn).

    Returns:
        Pipeline stats with total and counts per status
    """
    user_id = get_user_id(ctx)
    counts = await job_tracking_manager.get_status_counts(user_id)
    return PipelineStats.from_counts(counts).model_dump()


# =============================================================================
# ACTIVITY FEED TOOLS
# =============================================================================


@mcp.tool
async def get_recent_job_activities(
    limit: int = 20,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get recent activity across all your tracked jobs.

    Shows status changes, interview schedules, offers, etc.

    Args:
        limit: Max activities to return (default 20)

    Returns:
        List of recent job activities with job title and company name
    """
    user_id = get_user_id(ctx)
    activities = await job_tracking_manager.get_recent_activities(user_id, limit)
    return {
        "activities": [JobActivitySummary.from_dict(a).model_dump() for a in activities],
        "count": len(activities),
    }


@mcp.tool
async def get_recent_contact_activities(
    limit: int = 20,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get recent activity across all your tracked contacts.

    Shows emails sent, responses received, sequence events, etc.

    Args:
        limit: Max activities to return (default 20)

    Returns:
        List of recent contact activities
    """
    user_id = get_user_id(ctx)
    activities = await contact_relationship_manager.get_recent_activities(user_id, limit)
    return {
        "activities": [ContactActivitySummary.from_response(a).model_dump() for a in activities],
        "count": len(activities),
    }
