"""
Outreach Domain Models

Models for outreach operations including:
- Outreach message entity (database model)
- Outreach template entity
- Message status, direction, channel enums
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Enums
# =============================================================================


class MessageStatus(str, Enum):
    """Outreach message status."""
    DRAFT = "draft"
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    REPLIED = "replied"
    BOUNCED = "bounced"
    FAILED = "failed"


class MessageDirection(str, Enum):
    """Message direction."""
    OUTBOUND = "outbound"
    INBOUND = "inbound"


class MessageChannel(str, Enum):
    """Communication channel."""
    EMAIL = "email"
    LINKEDIN = "linkedin"
    SMS = "sms"


# =============================================================================
# Entity Models (Database)
# =============================================================================


class OutreachMessage(BaseModel):
    """
    Outreach message - renamed from email_messages.

    V2: Multi-channel support (email, LinkedIn, SMS), both directions.
    Added: attachments JSONB, updated_at timestamp.
    """
    id: str
    user_id: str
    contact_id: str
    sequence_id: Optional[str] = None
    template_id: Optional[str] = None

    @field_validator('id', 'user_id', 'contact_id', 'sequence_id', 'template_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    channel: str = "email"
    direction: str = "outbound"

    subject: Optional[str] = None
    body: str
    attachments: Optional[List[Dict[str, Any]]] = None  # [{filename, gcs_key, size_bytes, mime_type}]

    @field_validator('attachments', mode='before')
    @classmethod
    def parse_attachments(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Channel-specific external IDs
    external_message_id: Optional[str] = None
    external_thread_id: Optional[str] = None

    # Sequence context
    sequence_step: Optional[int] = None

    # Status
    status: str = "draft"

    # Timestamps
    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None

    # Error tracking
    error_message: Optional[str] = None
    bounce_type: Optional[str] = None

    class Config:
        from_attributes = True


class OutreachTemplate(BaseModel):
    """
    Outreach template - renamed from email_templates.

    V2: Multi-channel support.
    """
    id: str
    user_id: str

    @field_validator('id', 'user_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    name: str
    channel: str = "email"
    category: Optional[str] = None

    subject: Optional[str] = None
    body: str

    variables: List[str] = []

    @field_validator('variables', mode='before')
    @classmethod
    def parse_variables(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v

    # Attachment settings
    attach_resume: bool = False

    times_used: int = 0
    last_used_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Response Models
# =============================================================================


class OutreachMessageResponse(BaseModel):
    """Response model for outreach message operations."""
    id: str
    user_id: str
    contact_id: str
    sequence_id: Optional[str] = None
    template_id: Optional[str] = None
    channel: str
    direction: str
    subject: Optional[str] = None
    body: str
    attachments: Optional[List[Dict[str, Any]]] = None
    external_message_id: Optional[str] = None
    external_thread_id: Optional[str] = None
    sequence_step: Optional[int] = None
    status: str
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    bounce_type: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_message(cls, message: OutreachMessage) -> "OutreachMessageResponse":
        """Create response from OutreachMessage entity."""
        return cls(
            id=message.id,
            user_id=message.user_id,
            contact_id=message.contact_id,
            sequence_id=message.sequence_id,
            template_id=message.template_id,
            channel=message.channel,
            direction=message.direction,
            subject=message.subject,
            body=message.body,
            attachments=message.attachments,
            external_message_id=message.external_message_id,
            external_thread_id=message.external_thread_id,
            sequence_step=message.sequence_step,
            status=message.status,
            sent_at=message.sent_at,
            delivered_at=message.delivered_at,
            opened_at=message.opened_at,
            replied_at=message.replied_at,
            bounce_type=message.bounce_type,
            error_message=message.error_message,
            created_at=message.created_at,
            updated_at=message.updated_at,
        )


class OutreachTemplateResponse(BaseModel):
    """Response model for template operations."""
    id: str
    user_id: str
    name: str
    channel: str
    category: Optional[str] = None
    subject: Optional[str] = None
    body: str
    variables: List[str]
    attach_resume: bool
    times_used: int
    last_used_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_template(cls, template: OutreachTemplate) -> "OutreachTemplateResponse":
        """Create response from OutreachTemplate entity."""
        return cls(
            id=template.id,
            user_id=template.user_id,
            name=template.name,
            channel=template.channel,
            category=template.category,
            subject=template.subject,
            body=template.body,
            variables=template.variables or [],
            attach_resume=template.attach_resume,
            times_used=template.times_used,
            last_used_at=template.last_used_at,
            created_at=template.created_at,
            updated_at=template.updated_at,
        )


class PendingDraftContact(BaseModel):
    """Contact info nested in pending draft."""
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    company_name: Optional[str] = None


class PendingDraftSequence(BaseModel):
    """Sequence info nested in pending draft."""
    name: str
    step: int
    total_steps: int


class PendingDraft(BaseModel):
    """
    Pending draft awaiting approval.

    Returned by: get_pending_drafts
    """
    id: str
    contact_id: str
    contact: PendingDraftContact
    sequence: PendingDraftSequence
    subject: Optional[str] = None
    body: str
    created_at: datetime

    @field_validator('id', 'contact_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "PendingDraft":
        """Create from a DAO result dict (nested structure from contact_tracking_dao)."""
        contact_data = row["contact"]
        sequence_data = row["sequence"]
        return cls(
            id=row["id"],
            contact_id=row["contact_id"],
            contact=PendingDraftContact(
                first_name=contact_data["first_name"],
                last_name=contact_data["last_name"],
                email=contact_data["email"],
                title=contact_data["title"],
                company_name=contact_data["company_name"],
            ),
            sequence=PendingDraftSequence(
                name=sequence_data["name"],
                step=sequence_data["step"],
                total_steps=sequence_data["total_steps"],
            ),
            subject=row["subject"],
            body=row["body"],
            created_at=row["created_at"],
        )


class ContactThread(BaseModel):
    """
    Gmail thread for thread picker UI.

    Returned by: get_contact_threads
    """
    external_thread_id: str
    subject: Optional[str] = None
    last_message_at: datetime


class InboxProcessingResult(BaseModel):
    """
    Result from processing inbox for responses.

    Returned by: process_inbox_responses
    """
    responses_detected: int = 0
    contacts_processed: List[str] = []


class SendResult(BaseModel):
    """Returned by outreach_manager.send_message()."""
    message_id: str
    external_message_id: Optional[str] = None
    sent_at: Optional[datetime] = None
    message_type: str  # "sequence" | "one_off"


class DraftResult(BaseModel):
    """Returned by outreach_manager.save_draft()."""
    draft_id: str
    draft_type: str  # "sequence" | "one_off"
    contact_id: str
    contact_name: str
    subject: Optional[str] = None


class InboxReply(BaseModel):
    """A contact who replied and needs follow-up."""
    contact_id: str
    contact_name: str
    company_name: Optional[str] = None
    email: str
    last_response_at: datetime


class OutreachInbox(BaseModel):
    """Returned by outreach_manager.get_outreach_inbox()."""
    pending_drafts: List[Dict[str, Any]]
    new_replies: List[InboxReply]
    draft_count: int
    reply_count: int


class ConversationMessage(BaseModel):
    """A single message in a conversation thread."""
    direction: str
    body: str
    sent_at: Optional[str] = None
    subject: Optional[str] = None


class ConversationThread(BaseModel):
    """A Gmail thread in a conversation."""
    external_thread_id: Optional[str] = None
    subject: str
    last_activity: Optional[str] = None
    messages: List[ConversationMessage]


class Conversation(BaseModel):
    """Returned by outreach_manager.get_conversation()."""
    threads: List[ConversationThread]
    total_messages: int
