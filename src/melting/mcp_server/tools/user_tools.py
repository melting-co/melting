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
    Get your user profile and context.

    Returns your name, profile settings, preferences, and resume text.

    Returns:
        User context including name, profile, gmail_email, resume_text
    """
    user_id = get_user_id(ctx)
    context = await user_manager.get_user_context(user_id)
    resume_text = await user_manager.get_resume_text(user_id)
    gmail_info = await user_manager.get_gmail_info(user_id)

    return UserProfile.from_context(
        first_name=context.get("first_name"),
        last_name=context.get("last_name"),
        gmail_email=gmail_info.gmail_email if gmail_info else None,
        resume_text=resume_text,
        profile=context.get("profile"),
    ).model_dump()
