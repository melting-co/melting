"""MCP Resources for Outreach Data"""

import json

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.outreach.outreach_manager import outreach_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.helpers import format_pending_draft


@mcp.resource("outreach://pending-drafts")
async def get_pending_drafts_resource(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Email drafts awaiting approval.

    These are drafts from sequence enrollments that need review before sending.
    Use the send_email tool to send them.
    """
    user_id = get_current_user_id()
    drafts = await outreach_manager.get_pending_drafts(user_id)
    summaries = [format_pending_draft(d) for d in drafts]

    return json.dumps({"drafts": summaries, "count": len(summaries)})
