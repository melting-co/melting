"""
MCP Tools for Outreach Operations

Tools for managing email templates, drafting emails, and viewing conversations.
"""

from typing import Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.email_operations import get_conversation
from melting.core.template_manager import template_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.outreach_responses import (
    DraftResult,
    MessageSummary,
    PendingDraftSummary,
    SendResult,
    TemplateDetail,
    TemplateSummary,
    ThreadSummary,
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

    Args:
        channel: Filter by channel (email/linkedin/sms)
        category: Filter by category (initial/follow_up/final/custom)
        search: Search by template name
        limit: Max number to return (default 50)

    Returns:
        List of templates with name, subject, body, and variables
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


@mcp.tool
async def get_template(
    template_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get a specific template by ID.

    Args:
        template_id: UUID of the template

    Returns:
        Template details including name, subject, body, variables, and usage stats
    """
    user_id = get_user_id(ctx)
    template = await template_manager.get_template(user_id, template_id)
    return TemplateDetail.from_template_response(template).model_dump()


@mcp.tool
async def render_template(
    template_id: str,
    contact_id: Optional[str] = None,
    company_id: Optional[str] = None,
    job_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Render a template with real data.

    Substitutes {{variable}} placeholders with actual contact/company/job data.
    For example, {{contact.first_name}} becomes "John".

    Args:
        template_id: UUID of the template to render
        contact_id: Contact UUID for {{contact.*}} variables
        company_id: Company UUID for {{company.*}} variables
        job_id: Job UUID for {{job.*}} variables

    Returns:
        Rendered subject and body with variables replaced
    """
    user_id = get_user_id(ctx)
    rendered = await template_manager.render_template(
        user_id=user_id,
        template_id=template_id,
        contact_id=contact_id,
        company_id=company_id,
        job_id=job_id,
    )
    return rendered


# =============================================================================
# EMAIL TOOLS
# =============================================================================


@mcp.tool
async def draft_email(
    contact_id: str,
    subject: str,
    body: str,
    template_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Create a draft email for a contact.

    Creates a draft that can be reviewed before sending.
    Does NOT enroll the contact in any sequence - this is for one-off emails.

    Args:
        contact_id: UUID of the contact to email
        subject: Email subject
        body: Email body (can include {{variable}} placeholders)
        template_id: Optional template ID used to generate the draft

    Returns:
        Draft message details
    """
    user_id = get_user_id(ctx)
    draft = await contact_relationship_manager.create_one_off_draft(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
    )
    return DraftResult.from_message_response(draft, message="Draft created").model_dump()


@mcp.tool
async def send_email(
    contact_id: str,
    subject: str,
    body: str,
    template_id: Optional[str] = None,
    attach_resume: bool = False,
    gmail_thread_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Send an email to a contact immediately.

    Sends a one-off email without enrolling in any sequence.
    Use get_contact_threads first if you want to continue an existing conversation.

    Args:
        contact_id: UUID of the contact to email
        subject: Email subject
        body: Email body
        template_id: Optional template ID used
        attach_resume: Whether to attach your resume
        gmail_thread_id: Optional thread ID to reply to existing conversation

    Returns:
        Sent message details including Gmail message ID
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.send_one_off_email(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
        attach_resume=attach_resume,
        gmail_thread_id=gmail_thread_id,
    )
    return SendResult.from_message_response(result, message="Email sent").model_dump()


@mcp.tool
async def approve_draft(
    contact_id: str,
    edited_subject: Optional[str] = None,
    edited_body: Optional[str] = None,
    attach_resume: bool = False,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Approve and send a pending sequence draft.

    Use this to approve drafts from sequence enrollments (shown by get_pending_drafts).
    You can optionally edit the subject/body before sending.

    Args:
        contact_id: UUID of the contact with the pending draft
        edited_subject: Optional new subject (overrides draft)
        edited_body: Optional new body (overrides draft)
        attach_resume: Whether to attach your resume

    Returns:
        Updated tracking record showing enrollment status
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.approve_draft(
        user_id=user_id,
        contact_id=contact_id,
        edited_subject=edited_subject,
        edited_body=edited_body,
        attach_resume=attach_resume,
    )
    return SendResult.from_message_response(result, message="Draft approved and sent").model_dump()


@mcp.tool
async def get_contact_conversation(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get the email conversation history with a contact.

    Returns all sent and received messages, sorted by date (newest first).

    Args:
        contact_id: UUID of the contact

    Returns:
        List of messages with subject, body, sent_at, direction (inbound/outbound)
    """
    user_id = get_user_id(ctx)
    messages = await get_conversation(user_id, contact_id)
    summaries = [MessageSummary.from_message_response(m).model_dump() for m in messages]
    return {"messages": summaries, "count": len(messages)}


@mcp.tool
async def get_pending_drafts(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get all email drafts awaiting your approval.

    These are drafts from sequence enrollments that need review before sending.
    Use approve_draft to send them.

    Returns:
        List of pending drafts with contact info and message preview
    """
    user_id = get_user_id(ctx)
    drafts = await contact_relationship_manager.get_pending_drafts(user_id)
    summaries = [PendingDraftSummary.from_pending_draft(d).model_dump() for d in drafts]
    return {"drafts": summaries, "count": len(drafts)}


@mcp.tool
async def get_contact_threads(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get Gmail threads for a contact.

    Shows existing email conversations you can continue or reply to.
    Pass a thread ID to send_email to reply in that conversation.

    Args:
        contact_id: UUID of the contact

    Returns:
        List of threads with subject and last activity date
    """
    user_id = get_user_id(ctx)
    threads = await contact_relationship_manager.get_contact_threads(user_id, contact_id)
    # note: ThreadSummary keeps gmail_thread_id because it's needed for send_email replies
    summaries = [ThreadSummary.from_contact_thread(t).model_dump() for t in threads]
    return {"threads": summaries, "count": len(threads)}
