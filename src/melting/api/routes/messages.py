"""API routes for email messages (drafts and sent)"""
import asyncio
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach import email_service
from melting.core.repositories import contact_repository, message_repository
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/messages", tags=["messages"])

MAX_BATCH_SIZE = 10
BATCH_SEND_DELAY_SECONDS = 0.5


class UpdateMessageRequest(BaseModel):
    subject: Optional[str] = None
    body_text: Optional[str] = None
    to_name: Optional[str] = None


class BatchSendRequest(BaseModel):
    message_ids: List[str]


class SendMessageRequest(BaseModel):
    """Request to send an email directly to a contact."""
    contact_id: str
    subject: str
    body: str
    company_id: Optional[str] = None  # Defaults to contact's company
    template_id: Optional[str] = None  # For tracking which template was used
    gmail_thread_id: Optional[str] = None  # For reply threading in Gmail
    received_message_id: Optional[str] = None  # Mark this received message as handled after send


@handle_exceptions()
@router.get("/company/{company_id}")
async def list_messages_for_company(
    company_id: str,
    status: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    List messages for a company (for Messages tab).

    Args:
        company_id: Company UUID
        status: Optional filter ('draft', 'sent', 'failed')
        limit: Maximum results
        offset: Pagination offset

    Returns:
        {"status": "success", "data": {"messages": [...], "count": N}}
    """
    result = await message_repository.list_by_company(
        user_id=current_user.user_id,
        company_id=company_id,
        status=status,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.post("/send")
async def send_new_message(
    request: SendMessageRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Send a new email directly to a contact.

    Unlike /{message_id}/send which sends an existing draft, this endpoint
    creates and sends a message in one step. Used for template-based sending
    from the contact card.

    Requires:
        - Gmail to be connected
        - Contact to have an email address

    Returns:
        {"status": "success", "data": {...}, "message": "Message sent"}
    """
    # Get contact to retrieve email
    contact = await contact_repository.get(request.contact_id)

    if not contact.get("email"):
        raise ValidationException("Contact does not have an email address")

    # Get company_id from contact if not provided
    company_id = request.company_id or contact.get("company_id")

    # Send the email
    sent_message = await email_service.send_email(
        user_id=current_user.user_id,
        to_email=contact["email"],
        subject=request.subject,
        body=request.body,
        contact_id=request.contact_id,
        company_id=company_id,
        template_id=request.template_id,
        gmail_thread_id=request.gmail_thread_id,
        received_message_id=request.received_message_id
    )

    return {
        "status": "success",
        "data": sent_message,
        "message": "Message sent"
    }


@handle_exceptions()
@router.get("/{message_id}")
async def get_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get a specific message by ID.

    Returns:
        {"status": "success", "data": {...}}
    """
    message = await message_repository.get(
        user_id=current_user.user_id,
        message_id=message_id
    )

    return {
        "status": "success",
        "data": message
    }


@handle_exceptions()
@router.put("/{message_id}")
async def update_message(
    message_id: str,
    request: UpdateMessageRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update a draft message.

    Only draft messages can be edited.

    Returns:
        {"status": "success", "data": {...}}
    """
    # Build update data from non-None fields
    update_data = {k: v for k, v in request.model_dump().items() if v is not None}

    updated = await email_service.update_draft(
        user_id=current_user.user_id,
        message_id=message_id,
        data=update_data
    )

    return {
        "status": "success",
        "data": updated
    }


@handle_exceptions()
@router.delete("/{message_id}")
async def delete_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Delete a draft message.

    Only draft messages can be deleted.

    Returns:
        {"status": "success", "message": "Draft deleted"}
    """
    await email_service.delete_draft(
        user_id=current_user.user_id,
        message_id=message_id
    )

    return {
        "status": "success",
        "message": "Draft deleted"
    }


@handle_exceptions()
@router.post("/{message_id}/send")
async def send_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Send a draft message via Gmail.

    Only draft messages can be sent. Requires Gmail to be connected.

    Returns:
        {"status": "success", "data": {...}, "message": "Message sent"}
    """
    # Load draft to get email fields
    draft = await message_repository.get(
        user_id=current_user.user_id,
        message_id=message_id
    )

    if draft["status"] != "draft":
        raise ValidationException("Message is not a draft")

    # Send using unified entry point
    sent_message = await email_service.send_email(
        user_id=current_user.user_id,
        to_email=draft["to_email"],
        subject=draft["subject"],
        body=draft["body_text"],
        contact_id=draft.get("contact_id"),
        company_id=draft.get("company_id"),
        template_id=draft.get("template_id"),
        draft_id=message_id
    )

    return {
        "status": "success",
        "data": sent_message,
        "message": "Message sent"
    }


@handle_exceptions()
@router.post("/batch-send")
async def batch_send_messages(
    request: BatchSendRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Send multiple draft messages via Gmail.

    Sends up to 10 messages with a small delay between each to respect
    Gmail rate limits. Returns results for each message (partial success possible).

    Returns:
        {"status": "success", "data": {"results": [...], "sent": N, "failed": N}}
    """
    if len(request.message_ids) > MAX_BATCH_SIZE:
        raise ValidationException(f"Maximum {MAX_BATCH_SIZE} messages per batch")

    if not request.message_ids:
        raise ValidationException("No message IDs provided")

    results = []
    sent_count = 0
    failed_count = 0

    for i, message_id in enumerate(request.message_ids):
        # Add delay between sends (except for the first one)
        if i > 0:
            await asyncio.sleep(BATCH_SEND_DELAY_SECONDS)

        try:
            # Load draft to get email fields
            draft = await message_repository.get(
                user_id=current_user.user_id,
                message_id=message_id
            )

            if draft["status"] != "draft":
                raise ValidationException("Message is not a draft")

            # Send using unified entry point
            sent_message = await email_service.send_email(
                user_id=current_user.user_id,
                to_email=draft["to_email"],
                subject=draft["subject"],
                body=draft["body_text"],
                contact_id=draft.get("contact_id"),
                company_id=draft.get("company_id"),
                template_id=draft.get("template_id"),
                draft_id=message_id
            )
            results.append({
                "message_id": message_id,
                "status": "sent",
                "data": sent_message
            })
            sent_count += 1
        except Exception as e:
            app_logger.error(f"Batch send failed for message {message_id}: {e}")
            results.append({
                "message_id": message_id,
                "status": "failed",
                "error": str(e)
            })
            failed_count += 1

    return {
        "status": "success",
        "data": {
            "results": results,
            "sent": sent_count,
            "failed": failed_count
        }
    }
