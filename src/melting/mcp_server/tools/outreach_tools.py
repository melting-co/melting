"""
MCP Tools for Outreach Operations

Simplified API for managing email templates, drafting emails, and viewing conversations.
The system automatically handles sequence vs one-off routing - no need to check enrollment status.
"""

from typing import Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.template_manager import template_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.outreach_responses import (
    TemplateSummary,
)

# =============================================================================
# TEMPLATE TOOLS
# =============================================================================


@mcp.tool
async def get_templates(
    channel: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    List your email templates.

    Templates contain {{variable}} placeholders that get filled with contact/company data.
    Use template_id with save_message_draft or send_email to reference which template was used.

    Args:
        channel: Filter by channel (email/linkedin)
        category: Filter by category (initial/follow_up/final/custom)
        search: Search by template name
        limit: Max number to return (default 50)

    Returns:
        templates: List with id, name, subject, body, variables
        count: Number of templates
    """
    user_id = get_user_id(ctx)
    templates = await template_manager.list_templates(
        user_id=user_id,
        channel=channel,
        category=category,
        search=search,
        limit=limit,
    )
    summaries = [TemplateSummary.from_template_response(t).model_dump() for t in templates]
    return {"templates": summaries, "count": len(templates)}


# =============================================================================
# EMAIL TOOLS
#
# Unified API - the system automatically handles sequence vs one-off routing.
# No need to check enrollment status or use different tools for different cases.
# =============================================================================


@mcp.tool
async def save_message_draft(
    contact_id: str,
    subject: str,
    body: str,
    template_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Save an email draft for a contact.

    Works for any contact - the system automatically handles:
    - If contact has pending sequence step: updates that draft
    - If contact not in sequence: creates/updates one-off draft

    Call send_email when ready to send. Use get_outreach_inbox to see all drafts.

    Args:
        contact_id: UUID of the contact
        subject: Email subject
        body: Email body (fully written content, not a template)
        template_id: Optional template ID this draft was based on

    Returns:
        draft_id: ID of the saved draft
        draft_type: "sequence" or "one_off"
        contact_id: Contact UUID
        contact_name: Name of the contact
        subject: Saved subject
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.save_message_draft(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
    )
    return result


@mcp.tool
async def send_email(
    contact_id: str,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    template_id: Optional[str] = None,
    attach_resume: bool = False,
    gmail_thread_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Send an email to a contact.

    Works for any contact - the system automatically handles:
    - If contact has pending draft (sequence or one-off): sends that draft
      (subject/body override the draft if provided)
    - If no pending draft: sends new email with provided subject/body

    Use get_contact_conversation to find gmail_thread_id for replying to existing threads.

    Args:
        contact_id: UUID of the contact
        subject: Email subject (optional if pending draft exists)
        body: Email body (optional if pending draft exists)
        template_id: Optional template ID used
        attach_resume: Whether to attach your resume
        gmail_thread_id: Thread ID to reply in existing conversation

    Returns:
        message_id: ID of sent message
        gmail_message_id: Gmail message ID
        sent_at: Timestamp
        message_type: "sequence" or "one_off"
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.send_message(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
        attach_resume=attach_resume,
        gmail_thread_id=gmail_thread_id,
    )
    return result


@mcp.tool
async def get_outreach_inbox(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get your outreach inbox - drafts needing review and contacts who replied.

    Returns two sections:
    1. pending_drafts: Emails you've drafted but not sent (both sequence and one-off)
    2. new_replies: Contacts who have responded and need follow-up

    Use send_email to send pending drafts. Use get_contact_conversation to see
    full conversation with contacts who replied.

    Returns:
        pending_drafts: List of drafts with contact info, subject, body preview, draft_type
        new_replies: List of contacts who replied (contact_id, contact_name, last_response_at)
        draft_count: Total pending drafts
        reply_count: Total contacts with new replies
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.get_outreach_inbox(user_id)
    return result


@mcp.tool
async def get_contact_conversation(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get the full email conversation history with a contact.

    Returns all messages grouped by thread, with thread IDs for replying.
    Pass gmail_thread_id to send_email to continue a conversation in the same thread.

    Args:
        contact_id: UUID of the contact

    Returns:
        threads: List of conversation threads, each containing:
            - gmail_thread_id: Use this to reply in the same thread
            - subject: Thread subject
            - last_activity: Most recent message timestamp
            - messages: List of messages (direction, body, sent_at)
        total_messages: Total message count across all threads
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.get_conversation_with_threads(user_id, contact_id)
    return result
