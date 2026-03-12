"""
MCP Resources for Contact Data

Read-only resources for contact information and relationships.
"""

import json

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.contact_tracking_manager import contact_tracking_manager
from melting.core.outreach.outreach_manager import outreach_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.contact_responses import ContactDetail, ContactSummary
from melting.mcp_server.models.outreach_responses import ThreadSummary


@mcp.resource("contacts://tracked")
async def get_tracked_contacts_resource(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    User's tracked contacts list.

    Returns all contacts the user is tracking with temperature, tags, and outreach status.
    """
    user_id = get_current_user_id()
    result = await contact_tracking_manager.get_tracked_contacts(
        user_id=user_id,
        limit=100,
    )
    summaries = [ContactSummary.from_tracked_list_item(c).model_dump() for c in result.contacts]

    return json.dumps({"contacts": summaries, "count": result.total_count})


@mcp.resource("contact://{contact_id}")
async def get_contact_resource(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Detailed contact information.

    Includes contact details, company info, tracking status, and relationship data.
    """
    user_id = get_current_user_id()
    contact = await contact_tracking_manager.get_tracked_contact(user_id, contact_id)
    result = ContactDetail.from_tracked_with_details(contact)

    return json.dumps(result.model_dump())


@mcp.resource("contact://{contact_id}/conversation")
async def get_contact_conversation_resource(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Email conversation history with a contact.

    Returns all sent and received messages, sorted by date (newest first).
    """
    user_id = get_current_user_id()
    result = await outreach_manager.get_conversation(user_id, contact_id)
    return json.dumps(result)


@mcp.resource("contact://{contact_id}/threads")
async def get_contact_threads_resource(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Gmail threads for a contact.

    Shows existing email conversations. Thread IDs can be used with send_email
    tool to reply in that conversation.
    """
    user_id = get_current_user_id()
    threads = await outreach_manager.get_contact_threads(user_id, contact_id)
    summaries = [ThreadSummary.from_contact_thread(t).model_dump() for t in threads]

    return json.dumps({"threads": summaries, "count": len(summaries)})
