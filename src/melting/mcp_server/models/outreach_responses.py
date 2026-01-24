"""
MCP Response Models for Outreach Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields, Gmail IDs (except where needed for replies),
and internal timestamps.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from melting.core.models.outreach import (
    ContactThread,
    OutreachMessageResponse,
    OutreachTemplateResponse,
    PendingDraft,
)


def format_date(dt: Optional[datetime]) -> Optional[str]:
    """Format datetime as YYYY-MM-DD date string."""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d")


def truncate(text: Optional[str], max_length: int = 100) -> Optional[str]:
    """Truncate text to max length with ellipsis."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


class TemplateSummary(BaseModel):
    """
    Slim template for list views.

    Used by: get_templates
    """

    template_id: str
    name: str
    channel: str
    category: Optional[str] = None
    subject_preview: Optional[str] = None  # Truncated subject
    times_used: int = 0

    @classmethod
    def from_template_response(cls, template: OutreachTemplateResponse) -> "TemplateSummary":
        """Create from OutreachTemplateResponse."""
        return cls(
            template_id=template.id,
            name=template.name,
            channel=template.channel,
            category=template.category,
            subject_preview=truncate(template.subject, 60),
            times_used=template.times_used,
        )


class TemplateDetail(BaseModel):
    """
    Full template details for single-template views.

    Used by: get_template
    """

    template_id: str
    name: str
    channel: str
    category: Optional[str] = None
    subject: Optional[str] = None
    body: str
    variables: List[str] = []
    attach_resume: bool = False
    times_used: int = 0

    @classmethod
    def from_template_response(cls, template: OutreachTemplateResponse) -> "TemplateDetail":
        """Create from OutreachTemplateResponse."""
        return cls(
            template_id=template.id,
            name=template.name,
            channel=template.channel,
            category=template.category,
            subject=template.subject,
            body=template.body,
            variables=template.variables,
            attach_resume=template.attach_resume,
            times_used=template.times_used,
        )


class MessageSummary(BaseModel):
    """
    Slim message for conversation list.

    Used by: get_contact_conversation
    """

    message_id: str
    subject: Optional[str] = None
    direction: str  # "outbound" or "inbound"
    status: str
    sent_at: Optional[str] = None  # YYYY-MM-DD
    snippet: Optional[str] = None  # First 100 chars of body

    @classmethod
    def from_message_response(cls, message: OutreachMessageResponse) -> "MessageSummary":
        """Create from OutreachMessageResponse."""
        return cls(
            message_id=message.id,
            subject=message.subject,
            direction=message.direction,
            status=message.status,
            sent_at=format_date(message.sent_at),
            snippet=truncate(message.body, 100),
        )


class DraftResult(BaseModel):
    """
    Result of draft creation.

    Used by: draft_email
    """

    message_id: str
    contact_id: str
    subject: Optional[str] = None
    status: str
    message: str

    @classmethod
    def from_message_response(
        cls,
        msg: OutreachMessageResponse,
        message: str = "Draft created",
    ) -> "DraftResult":
        """Create from OutreachMessageResponse."""
        return cls(
            message_id=msg.id,
            contact_id=msg.contact_id,
            subject=msg.subject,
            status=msg.status,
            message=message,
        )


class SendResult(BaseModel):
    """
    Result of send operations.

    Used by: send_email, approve_draft
    """

    message_id: str
    contact_id: str
    subject: Optional[str] = None
    status: str
    message: str

    @classmethod
    def from_message_response(
        cls,
        msg: OutreachMessageResponse,
        message: str = "Email sent",
    ) -> "SendResult":
        """Create from OutreachMessageResponse."""
        return cls(
            message_id=msg.id,
            contact_id=msg.contact_id,
            subject=msg.subject,
            status=msg.status,
            message=message,
        )


class PendingDraftSummary(BaseModel):
    """
    Slim pending draft for approval list.

    Used by: get_pending_drafts
    """

    draft_id: str
    contact_id: str
    contact_name: str
    company: Optional[str] = None
    subject: Optional[str] = None
    sequence_name: str
    step_number: int
    total_steps: int

    @classmethod
    def from_pending_draft(cls, draft: PendingDraft) -> "PendingDraftSummary":
        """Create from PendingDraft."""
        # Combine first + last name
        first = draft.contact.first_name or ""
        last = draft.contact.last_name or ""
        contact_name = f"{first} {last}".strip() or "Unknown"

        return cls(
            draft_id=draft.id,
            contact_id=draft.contact_id,
            contact_name=contact_name,
            company=draft.contact.company_name,
            subject=draft.subject,
            sequence_name=draft.sequence.name,
            step_number=draft.sequence.step,
            total_steps=draft.sequence.total_steps,
        )


class ThreadSummary(BaseModel):
    """
    Gmail thread for reply selection.

    Used by: get_contact_threads

    NOTE: gmail_thread_id is intentionally included here because
    the agent needs it to reply to existing conversations via send_email.
    """

    gmail_thread_id: str  # Required for send_email replies
    subject: Optional[str] = None
    last_message_at: str  # YYYY-MM-DD

    @classmethod
    def from_contact_thread(cls, thread: ContactThread) -> "ThreadSummary":
        """Create from ContactThread."""
        return cls(
            gmail_thread_id=thread.gmail_thread_id,
            subject=thread.subject,
            last_message_at=format_date(thread.last_message_at),
        )
