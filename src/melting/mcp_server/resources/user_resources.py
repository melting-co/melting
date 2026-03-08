"""
MCP Resources for User Data

Read-only resources for user profile and context.
"""

import json

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.user_manager import user_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.user_responses import UserProfile


@mcp.resource("user://profile")
async def get_user_profile_resource(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    User profile and preferences.

    Returns user's name, profile settings, preferences, and resume info.
    Use this for personalization context when drafting messages or matching jobs.
    """
    user_id = get_current_user_id()
    context = await user_manager.get_user_context(user_id)
    resume_info = await user_manager.get_resume_info(user_id)
    gmail_info = await user_manager.get_gmail_info(user_id)

    profile = UserProfile.from_context(
        first_name=context.get("first_name"),
        last_name=context.get("last_name"),
        gmail_email=gmail_info.gmail_email if gmail_info else None,
        has_resume=resume_info is not None,
        resume_filename=resume_info.file_name if resume_info else None,
        profile=context.get("profile"),
    )

    return json.dumps(profile.model_dump())
