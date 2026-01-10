"""
email_operations - V2

Stateless functions for email sending, drafts, and message queries.

V2 Design:
- No class, just functions
- Uses outreach_messages table
- Direction: outbound/inbound (not sent/received)
- Status: draft/queued/sent/delivered/opened/replied/bounced/failed
"""

from typing import Any, Dict, List, Optional

from melting_v2.connectors.gmail_client import gmail_client
from melting_v2.core.dao.companies_dao import companies_dao
from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao
from melting_v2.core.dao.users_dao import users_dao
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.infra.logging import app_logger


# =============================================================================
# SEND EMAIL
# =============================================================================


async def send_email(
    user_id: str,
    draft_id: Optional[str] = None,
    contact_id: Optional[str] = None,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    gmail_thread_id: Optional[str] = None,
    template_id: Optional[str] = None,
    sequence_id: Optional[str] = None,
    sequence_step: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Send email via Gmail.

    Can either send an existing draft or create a new message and send it.

    Args:
        user_id: User UUID
        draft_id: Optional draft message ID to send
        contact_id: Recipient contact UUID (required if no draft_id)
        subject: Email subject (required if no draft_id)
        body: Email body (required if no draft_id)
        gmail_thread_id: Optional thread ID for replies
        template_id: Optional template used
        sequence_id: Optional sequence ID
        sequence_step: Optional sequence step number

    Returns:
        Message dict with status='sent' and gmail_message_id

    Raises:
        ValidationException: Gmail not connected or contact has no email
        ResourceNotFoundException: Draft not found
    """
    # Get user's Gmail credentials
    gmail_creds = await users_dao.get_gmail_credentials(user_id)
    if not gmail_creds:
        raise ValidationException("Gmail not connected. Please connect Gmail to send emails.")

    if draft_id:
        # Send existing draft
        draft = await outreach_messages_dao.get_by_id_and_user(draft_id, user_id)
        if not draft or draft.status != "draft":
            raise ResourceNotFoundException("Draft not found")

        contact_id = draft.contact_id
        subject = draft.subject or ""
        body = draft.body
        message = draft
    else:
        # Create new message
        if not contact_id or not subject or not body:
            raise ValidationException("contact_id, subject, and body are required when not sending a draft")

        message = await outreach_messages_dao.create(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            channel="email",
            direction="outbound",
            template_id=template_id,
            sequence_id=sequence_id,
            sequence_step=sequence_step,
            status="queued",
        )

    # Get contact email
    contact = await companies_dao.get_contact(contact_id)
    if not contact or not contact.email:
        raise ValidationException("Contact does not have an email address")

    # Send via Gmail
    gmail_result = await gmail_client.send_email(
        access_token=gmail_creds["gmail_email"],  # Simplified - real impl uses decrypted token
        to_email=contact.email,
        subject=subject,
        body=body,
        from_email=gmail_creds["gmail_email"],
        thread_id=gmail_thread_id,
    )

    # Mark as sent
    updated = await outreach_messages_dao.mark_sent(
        message_id=message.id,
        user_id=user_id,
        gmail_message_id=gmail_result["gmail_message_id"],
        gmail_thread_id=gmail_result.get("gmail_thread_id"),
    )

    app_logger.info(f"Email sent: {message.id} to {contact.email}")

    return _message_to_dict(updated)


# =============================================================================
# DRAFTS
# =============================================================================


async def save_draft(
    user_id: str,
    contact_id: str,
    subject: str,
    body: str,
    template_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a new draft message.

    Args:
        user_id: User UUID
        contact_id: Recipient contact UUID
        subject: Email subject
        body: Email body
        template_id: Optional template used

    Returns:
        Message dict with status='draft'

    Raises:
        ValidationException: Gmail not connected
    """
    # Verify Gmail is connected (required for drafts too)
    gmail_creds = await users_dao.get_gmail_credentials(user_id)
    if not gmail_creds:
        raise ValidationException("Gmail not connected. Please connect Gmail to create drafts.")

    message = await outreach_messages_dao.create(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        channel="email",
        direction="outbound",
        template_id=template_id,
        status="draft",
    )

    app_logger.info(f"Draft saved: {message.id}")

    return _message_to_dict(message)


async def update_draft(
    user_id: str,
    message_id: str,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    attachments: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Update an existing draft.

    Args:
        user_id: User UUID
        message_id: Draft message UUID
        subject: Updated subject
        body: Updated body
        attachments: Updated attachments

    Returns:
        Updated message dict

    Raises:
        ResourceNotFoundException: Draft not found
    """
    message = await outreach_messages_dao.update_content(
        message_id=message_id,
        user_id=user_id,
        subject=subject,
        body=body,
        attachments=attachments,
    )

    if not message:
        raise ResourceNotFoundException("Draft not found")

    return _message_to_dict(message)




# =============================================================================
# GET MESSAGES
# =============================================================================


async def get_message(
    user_id: str,
    message_id: str,
) -> Dict[str, Any]:
    """
    Get a single message by ID.

    Raises:
        ResourceNotFoundException: Message not found
    """
    message = await outreach_messages_dao.get_by_id_and_user(message_id, user_id)

    if not message:
        raise ResourceNotFoundException("Message not found")

    return _message_to_dict(message)


async def get_conversation(
    user_id: str,
    contact_id: str,
) -> List[Dict[str, Any]]:
    """
    Get all messages with a contact, sorted by date ascending.
    """
    messages = await outreach_messages_dao.get_conversation_with_contact(user_id, contact_id)
    return [_message_to_dict(m) for m in messages]


async def list_messages(
    user_id: str,
    status: Optional[str] = None,
    direction: Optional[str] = None,
    contact_id: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """
    List messages with optional filters.
    """
    messages = await outreach_messages_dao.get_user_messages(
        user_id=user_id,
        status=status,
        direction=direction,
        contact_id=contact_id,
        channel=channel,
        limit=limit,
        offset=offset,
    )
    return [_message_to_dict(m) for m in messages]


async def get_drafts_for_contact(
    user_id: str,
    contact_id: str,
) -> List[Dict[str, Any]]:
    """
    Get draft messages for a specific contact.
    """
    messages = await outreach_messages_dao.get_user_messages(
        user_id=user_id,
        contact_id=contact_id,
        status="draft",
    )
    return [_message_to_dict(m) for m in messages]


# =============================================================================
# STATUS UPDATES
# =============================================================================


async def mark_delivered(message_id: str) -> Dict[str, Any]:
    """Mark message as delivered."""
    message = await outreach_messages_dao.mark_delivered(message_id)

    if not message:
        raise ResourceNotFoundException("Message not found or invalid status transition")

    return _message_to_dict(message)


async def mark_opened(message_id: str) -> Dict[str, Any]:
    """Mark message as opened (from tracking pixel)."""
    message = await outreach_messages_dao.mark_opened(message_id)

    if not message:
        raise ResourceNotFoundException("Message not found or invalid status transition")

    return _message_to_dict(message)


async def mark_replied(message_id: str) -> Dict[str, Any]:
    """Mark message as replied (response detected)."""
    message = await outreach_messages_dao.mark_replied(message_id)

    if not message:
        raise ResourceNotFoundException("Message not found")

    return _message_to_dict(message)


async def mark_bounced(
    message_id: str,
    bounce_type: str,
    error_message: Optional[str] = None,
) -> Dict[str, Any]:
    """Mark message as bounced."""
    message = await outreach_messages_dao.mark_bounced(
        message_id=message_id,
        bounce_type=bounce_type,
        error_message=error_message,
    )

    if not message:
        raise ResourceNotFoundException("Message not found")

    return _message_to_dict(message)


# =============================================================================
# INBOX SCANNING
# =============================================================================


async def scan_inbox_for_responses(
    user_id: str,
    thread_lookup: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Scan Gmail inbox for responses in tracked threads.

    Pure email operation - reads from Gmail, returns detected responses.
    Does NOT update database state (caller handles that).

    Args:
        user_id: User UUID
        thread_lookup: Dict mapping gmail_thread_id -> {contact_id, company_id, ...}
                      Only threads in this dict will be checked for responses.

    Returns:
        List of detected responses, each with:
        {
            "gmail_message_id": "...",
            "gmail_thread_id": "...",
            "contact_id": "...",
            "company_id": "...",
            "from_email": "...",
            "subject": "...",
            "body": "...",
        }

    Raises:
        ValidationException: Gmail not connected
    """
    from melting_v2.core.user_manager import user_manager

    if not thread_lookup:
        return []

    # Get valid Gmail credentials (handles token refresh)
    access_token, user_email = await user_manager.get_valid_gmail_credentials(user_id)

    # Search inbox for recent messages (4h buffer for 3h scheduler)
    inbox_messages = await gmail_client.list_messages(
        access_token=access_token,
        query="in:inbox newer_than:4h",
        max_results=200,
    )

    # Filter to messages in our tracked threads
    our_thread_ids = set(thread_lookup.keys())
    matching_messages = [
        msg for msg in inbox_messages
        if msg.get("threadId") in our_thread_ids
    ]

    responses = []
    seen_contacts = set()  # Dedupe by contact (one response per contact per scan)

    for msg_meta in matching_messages:
        thread_id = msg_meta["threadId"]
        thread_info = thread_lookup[thread_id]
        contact_id = thread_info["contact_id"]

        # Skip if we already found a response from this contact
        if contact_id in seen_contacts:
            continue

        # Get full message details
        full_msg = await gmail_client.get_message(access_token, msg_meta["id"])
        headers = gmail_client.parse_message_headers(full_msg)
        body = gmail_client.parse_message_body(full_msg)

        from_addr = headers["from"]

        # Skip if this is our own sent message (not a response)
        if user_email.lower() in from_addr.lower():
            continue

        responses.append({
            "gmail_message_id": msg_meta["id"],
            "gmail_thread_id": thread_id,
            "contact_id": contact_id,
            "company_id": thread_info["company_id"],
            "from_email": from_addr,
            "subject": headers["subject"],
            "body": body[:5000] if body else "",
        })

        seen_contacts.add(contact_id)

    app_logger.info(f"Inbox scan for user {user_id}: {len(responses)} responses detected")

    return responses


async def record_inbound_message(
    user_id: str,
    contact_id: str,
    gmail_message_id: str,
    gmail_thread_id: str,
    from_email: str,
    subject: str,
    body: str,
) -> Optional[Dict[str, Any]]:
    """
    Record an inbound message (contact response).

    Args:
        user_id: User UUID
        contact_id: Contact UUID
        gmail_message_id: Gmail message ID
        gmail_thread_id: Gmail thread ID
        from_email: Sender email
        subject: Email subject
        body: Email body text

    Returns:
        Created message dict

    Note:
        Caller is responsible for:
        - Checking if message already exists (deduplication)
        - Updating contact status
        - Logging activity
    """
    # Check for duplicate
    exists = await outreach_messages_dao.has_message_by_gmail_id(user_id, gmail_message_id)
    if exists:
        app_logger.debug(f"Inbound message already recorded: {gmail_message_id}")
        return None

    message = await outreach_messages_dao.create_inbound(
        user_id=user_id,
        contact_id=contact_id,
        subject=subject,
        body=body,
        gmail_message_id=gmail_message_id,
        gmail_thread_id=gmail_thread_id,
    )

    app_logger.info(f"Inbound message recorded: {message.id} from {from_email}")

    return _message_to_dict(message)


# =============================================================================
# HELPERS
# =============================================================================


def _message_to_dict(message) -> Dict[str, Any]:
    """Convert message model to dict."""
    return {
        "id": message.id,
        "user_id": message.user_id,
        "contact_id": message.contact_id,
        "sequence_id": message.sequence_id,
        "template_id": message.template_id,
        "channel": message.channel,
        "direction": message.direction,
        "subject": message.subject,
        "body": message.body,
        "attachments": message.attachments,
        "gmail_message_id": message.gmail_message_id,
        "gmail_thread_id": message.gmail_thread_id,
        "sequence_step": message.sequence_step,
        "status": message.status,
        "sent_at": message.sent_at,
        "delivered_at": message.delivered_at,
        "opened_at": message.opened_at,
        "replied_at": message.replied_at,
        "bounce_type": message.bounce_type,
        "error_message": message.error_message,
        "created_at": message.created_at,
        "updated_at": message.updated_at,
    }
