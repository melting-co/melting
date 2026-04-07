"""MCP Tools for LinkedIn Outreach"""

from typing import Annotated

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.linkedin_manager import linkedin_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id


@mcp.tool
async def send_linkedin_connect(
    contact_id: Annotated[str, Field(description="UUID of the tracked contact")],
    linkedin_url: Annotated[str, Field(description="LinkedIn profile URL (linkedin.com/in/...)")],
    message: Annotated[str, Field(description="Connect note (max 300 chars)")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """Send a LinkedIn connect request with a personalized note via the Chrome extension.

    The extension opens the LinkedIn profile, clicks Connect, adds the note,
    and sends the invitation. On success, the outreach is recorded in Melting.

    Requires the Chrome extension to be connected.
    """
    return await linkedin_manager.send_connect_request(
        user_id=user_id,
        contact_id=contact_id,
        linkedin_url=linkedin_url,
        message=message,
    )
