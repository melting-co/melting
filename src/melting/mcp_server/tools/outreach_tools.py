"""
MCP Tools for Outreach Operations

Simplified API for managing email templates, drafting emails, and viewing conversations.
The system automatically handles sequence vs one-off routing - no need to check enrollment status.
"""

from typing import Annotated, Literal, Optional

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.outreach.outreach_manager import outreach_manager
from melting.core.outreach.template_manager import template_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.outreach_responses import (
    ConversationResult,
    DraftSaveResult,
    EmailSendResult,
    OutreachInboxResult,
    TemplateListResult,
    TemplateSummary,
)

# Type aliases for common Literal types
TemplateChannel = Literal["email", "linkedin"]
TemplateCategory = Literal["initial", "follow_up", "final", "custom"]

# =============================================================================
# TEMPLATE TOOLS
# =============================================================================


@mcp.tool
async def get_templates(
    channel: Annotated[Optional[TemplateChannel], Field(description="Filter by channel: email, linkedin")] = None,
    category: Annotated[Optional[TemplateCategory], Field(description="Filter by category: initial, follow_up, final, custom")] = None,
    search: Annotated[Optional[str], Field(description="Search by template name")] = None,
    limit: Annotated[int, Field(description="Max templates to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
) -> TemplateListResult:
    """
    List your email templates.

    Templates contain {{variable}} placeholders that get filled with contact/company data.
    Use template_id with save_message_draft or send_email to reference which template was used.
    """
    templates = await template_manager.list_templates(
        user_id=user_id,
        channel=channel,
        category=category,
        search=search,
        limit=limit,
    )
    summaries = [TemplateSummary.from_template_response(t) for t in templates]
    return TemplateListResult(templates=summaries, count=len(templates))


# =============================================================================
# EMAIL TOOLS
#
# Unified API - the system automatically handles sequence vs one-off routing.
# No need to check enrollment status or use different tools for different cases.
# =============================================================================


@mcp.tool
async def save_message_draft(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    subject: Annotated[str, Field(description="Email subject")],
    body: Annotated[str, Field(description="Email body (fully written content, not a template)")],
    template_id: Annotated[Optional[str], Field(description="Template ID this draft was based on")] = None,
    user_id: str = Depends(get_current_user_id),
) -> DraftSaveResult:
    """
    Save an email draft for a contact.

    Works for any contact - the system automatically handles:
    - If contact has pending sequence step: updates that draft
    - If contact not in sequence: creates/updates one-off draft

    Call send_email when ready to send. Use get_outreach_inbox to see all drafts.
    """
    result = await outreach_manager.save_draft(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
    )
    return DraftSaveResult(
        draft_id=result.draft_id,
        draft_type=result.draft_type,
        contact_id=result.contact_id,
        contact_name=result.contact_name,
        subject=result.subject,
    )


@mcp.tool
async def send_email(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    subject: Annotated[Optional[str], Field(description="Email subject (optional if pending draft exists)")] = None,
    body: Annotated[Optional[str], Field(description="Email body (optional if pending draft exists)")] = None,
    template_id: Annotated[Optional[str], Field(description="Template ID used")] = None,
    attach_resume: Annotated[bool, Field(description="Whether to attach your resume")] = False,
    external_thread_id: Annotated[Optional[str], Field(description="Thread ID to reply in existing conversation")] = None,
    user_id: str = Depends(get_current_user_id),
) -> EmailSendResult:
    """
    Send an email to a contact.

    Works for any contact - the system automatically handles:
    - If contact has pending draft (sequence or one-off): sends that draft
      (subject/body override the draft if provided)
    - If no pending draft: sends new email with provided subject/body

    Use get_contact_conversation to find external_thread_id for replying to existing threads.
    """
    result = await outreach_manager.send_message(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        template_id=template_id,
        attach_resume=attach_resume,
        external_thread_id=external_thread_id,
    )
    return EmailSendResult(
        message_id=result.message_id,
        external_message_id=result.external_message_id,
        sent_at=result.sent_at.isoformat() if result.sent_at else None,
        message_type=result.message_type,
    )


@mcp.tool
async def get_outreach_inbox(
    user_id: str = Depends(get_current_user_id),
) -> OutreachInboxResult:
    """
    Get your outreach inbox - drafts needing review and contacts who replied.

    Returns two sections:
    1. pending_drafts: Emails you've drafted but not sent (both sequence and one-off)
    2. new_replies: Contacts who have responded and need follow-up

    Use send_email to send pending drafts. Use get_contact_conversation to see
    full conversation with contacts who replied.
    """
    result = await outreach_manager.get_outreach_inbox(user_id)
    return OutreachInboxResult(
        pending_drafts=result["pending_drafts"],
        new_replies=result["new_replies"],
        draft_count=result["draft_count"],
        reply_count=result["reply_count"],
    )


@mcp.tool
async def get_contact_conversation(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    user_id: str = Depends(get_current_user_id),
) -> ConversationResult:
    """
    Get the full email conversation history with a contact.

    Returns all messages grouped by thread, with thread IDs for replying.
    Pass external_thread_id to send_email to continue a conversation in the same thread.

    Each message includes:
    - status: "draft" (not sent), "sent", "delivered", "opened", "replied", "bounced", "failed"
    - sent_at: null for drafts, timestamp for sent messages
    - sequence_id/sequence_step: if part of a sequence
    """
    result = await outreach_manager.get_conversation(user_id, contact_id)
    return ConversationResult(
        threads=result["threads"],
        total_messages=result["total_messages"],
    )
