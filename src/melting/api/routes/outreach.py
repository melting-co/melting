"""API routes for outreach: messages, templates, sequences, and outreach reports"""
import asyncio
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach import (
    message_manager,
    template_renderer,
)
from melting.core.outreach.sequence_manager import (
    AdvanceReason,
    CreateSequenceRequest,
    EnrollContactsRequest,
    UpdateDraftRequest,
    UpdateSequenceRequest,
    sequence_manager,
)
from melting.core.outreach.template_manager import template_manager

# Router handles multiple prefixes - mounted separately in main.py
messages_router = APIRouter(prefix="/api/messages", tags=["messages"])
templates_router = APIRouter(prefix="/api/templates", tags=["templates"])
outreach_router = APIRouter(prefix="/api/outreach", tags=["outreach"])

MAX_BATCH_SIZE = 10
BATCH_SEND_DELAY_SECONDS = 0.5


# ============================================
# MESSAGE REQUEST MODELS
# ============================================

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
    company_id: Optional[str] = None
    template_id: Optional[str] = None
    gmail_thread_id: Optional[str] = None
    received_message_id: Optional[str] = None


# ============================================
# TEMPLATE REQUEST MODELS
# ============================================

class CreateTemplateRequest(BaseModel):
    name: str
    subject_template: str
    body_template: str
    description: Optional[str] = None
    category: str = "general"
    is_system: bool = False


class UpdateTemplateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    subject_template: Optional[str] = None
    body_template: Optional[str] = None
    category: Optional[str] = None


class DuplicateTemplateRequest(BaseModel):
    new_name: Optional[str] = None


class PreviewTemplateRequest(BaseModel):
    subject_template: str
    body_template: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


class PreviewExistingTemplateRequest(BaseModel):
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


# ============================================
# MESSAGE ENDPOINTS
# ============================================

@handle_exceptions()
@messages_router.get("/company/{company_id}")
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
    result = await message_manager.list_messages_for_company(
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
@messages_router.post("/send")
async def send_new_message(
    request: SendMessageRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Create and send a new email in one step.

    Use this endpoint when composing a message directly (e.g., template-based
    sending, replies). For sending an existing draft, use POST /messages/{id}/send.

    If the contact is enrolled in a sequence with DRAFT_PENDING status,
    auto-advances to the next step.

    Requires:
        - Gmail to be connected
        - Contact to have an email address

    Returns:
        {"status": "success", "data": {...}, "message": "Message sent"}
    """
    # Send the email
    sent_message = await message_manager.send_message(
        user_id=current_user.user_id,
        contact_id=request.contact_id,
        subject=request.subject,
        body=request.body,
        company_id=request.company_id,
        template_id=request.template_id,
        gmail_thread_id=request.gmail_thread_id,
        received_message_id=request.received_message_id,
    )

    # Handle sequence enrollment if contact is enrolled (auto-advances DRAFT_PENDING)
    if request.company_id:
        await sequence_manager.handle_send_for_enrolled_contact(
            user_id=current_user.user_id,
            company_id=request.company_id,
            contact_id=request.contact_id,
            sent_subject=request.subject,
        )

    return {
        "status": "success",
        "data": {"message": sent_message},
        "message": "Message sent"
    }


@handle_exceptions()
@messages_router.get("/contact/{contact_id}/conversation")
async def get_conversation_with_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get full email conversation with a contact.

    Returns all sent and received messages ordered chronologically.

    Returns:
        {"status": "success", "data": {"messages": [...]}}
    """
    messages = await message_manager.get_conversation(
        user_id=current_user.user_id,
        contact_id=contact_id
    )

    return {
        "status": "success",
        "data": {"messages": messages}
    }


@handle_exceptions()
@messages_router.get("/{message_id}")
async def get_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get a specific message by ID.

    Returns:
        {"status": "success", "data": {...}}
    """
    message = await message_manager.get_message(
        user_id=current_user.user_id,
        message_id=message_id
    )

    return {
        "status": "success",
        "data": message
    }


@handle_exceptions()
@messages_router.put("/{message_id}")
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
    update_data = {k: v for k, v in request.model_dump().items() if v is not None}

    updated = await message_manager.update_draft(
        user_id=current_user.user_id,
        message_id=message_id,
        data=update_data
    )

    return {
        "status": "success",
        "data": updated
    }


@handle_exceptions()
@messages_router.delete("/{message_id}")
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
    await message_manager.delete_draft(
        user_id=current_user.user_id,
        message_id=message_id
    )

    return {
        "status": "success",
        "message": "Draft deleted"
    }


@handle_exceptions()
@messages_router.post("/{message_id}/send")
async def send_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Send an existing draft message via Gmail.

    Use this endpoint when a draft already exists in the database (e.g., from
    sequence draft generation or studio). For creating and sending a message
    in one step, use POST /messages/send instead.

    If the contact is enrolled in a sequence with DRAFT_PENDING status,
    auto-advances to the next step.

    Requires:
        - Message must exist and have status='draft'
        - Gmail to be connected

    Returns:
        {"status": "success", "data": {...}, "message": "Message sent"}
    """
    sent_message = await message_manager.send_draft(
        user_id=current_user.user_id,
        message_id=message_id
    )

    # Handle sequence enrollment if contact is enrolled (auto-advances DRAFT_PENDING)
    if sent_message.company_id and sent_message.contact_id:
        await sequence_manager.handle_send_for_enrolled_contact(
            user_id=current_user.user_id,
            company_id=sent_message.company_id,
            contact_id=sent_message.contact_id,
            sent_subject=sent_message.subject,
        )

    return {
        "status": "success",
        "data": sent_message,
        "message": "Message sent"
    }


@handle_exceptions()
@messages_router.post("/batch-send")
async def batch_send_messages(
    request: BatchSendRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Send multiple existing draft messages via Gmail.

    Sends up to 10 messages with a small delay between each to respect
    Gmail rate limits. Returns results for each message (partial success possible).

    If any contact is enrolled in a sequence with DRAFT_PENDING status,
    auto-advances to the next step.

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
        if i > 0:
            await asyncio.sleep(BATCH_SEND_DELAY_SECONDS)

        try:
            sent_message = await message_manager.send_draft(
                user_id=current_user.user_id,
                message_id=message_id
            )

            # Handle sequence enrollment if contact is enrolled
            if sent_message.company_id and sent_message.contact_id:
                await sequence_manager.handle_send_for_enrolled_contact(
                    user_id=current_user.user_id,
                    company_id=sent_message.company_id,
                    contact_id=sent_message.contact_id,
                    sent_subject=sent_message.subject,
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


# ============================================
# TEMPLATE LIST ENDPOINTS
# ============================================

@handle_exceptions()
@templates_router.get("")
async def list_templates(
    category: Optional[str] = None,
    favorites_only: bool = False,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    List all templates for the current user with placeholders and categories.
    Returns both user-created templates and system templates (excluding hidden).
    """
    result = await template_manager.list_all_for_user(
        user_id=current_user.user_id,
        category=category,
        favorites_only=favorites_only,
        search=search,
        limit=limit,
        offset=offset
    )

    placeholders = template_renderer.get_available_placeholders()
    categories = template_manager.get_categories()

    return {
        "status": "success",
        "data": {
            **result,
            "placeholders": placeholders,
            "categories": categories
        }
    }


# ============================================
# TEMPLATE CRUD ENDPOINTS
# ============================================

@handle_exceptions()
@templates_router.post("")
async def create_template(
    request: CreateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Create a new template.
    Admins can create platform templates by setting is_system=True.
    """
    template = await template_manager.create(
        user_id=current_user.user_id,
        name=request.name,
        subject_template=request.subject_template,
        body_template=request.body_template,
        description=request.description,
        category=request.category,
        is_admin=current_user.is_admin,
        create_as_system=request.is_system
    )

    return {
        "status": "success",
        "message": "Template created successfully",
        "data": template
    }


@handle_exceptions()
@templates_router.get("/{template_id}")
async def get_template(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get a specific template by ID."""
    template = await template_manager.get(template_id)

    return {
        "status": "success",
        "data": template
    }


@handle_exceptions()
@templates_router.put("/{template_id}")
async def update_template(
    template_id: str,
    request: UpdateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update a template.
    Users can update their own templates.
    Admins can update system templates.
    """
    template = await template_manager.update(
        user_id=current_user.user_id,
        template_id=template_id,
        is_admin=current_user.is_admin,
        name=request.name,
        description=request.description,
        subject_template=request.subject_template,
        body_template=request.body_template,
        category=request.category
    )

    return {
        "status": "success",
        "message": "Template updated successfully",
        "data": template
    }


@handle_exceptions()
@templates_router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    response: Response,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Delete a user template or hide a system template.
    - User templates: Actually deleted (soft delete)
    - System templates: Hidden from user's view
    """
    result = await template_manager.delete_or_hide(
        user_id=current_user.user_id,
        template_id=template_id
    )

    if result["action"] == "deleted":
        response.status_code = 204
        return {
            "status": "success",
            "message": "Template deleted"
        }
    else:
        return {
            "status": "success",
            "message": "Template hidden from your view",
            "data": result
        }


# ============================================
# TEMPLATE ACTIONS
# ============================================

@handle_exceptions()
@templates_router.post("/{template_id}/duplicate")
async def duplicate_template(
    template_id: str,
    request: DuplicateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Duplicate a template into user's own templates."""
    template = await template_manager.duplicate(
        user_id=current_user.user_id,
        template_id=template_id,
        new_name=request.new_name
    )

    return {
        "status": "success",
        "message": "Template duplicated successfully",
        "data": template
    }


@handle_exceptions()
@templates_router.patch("/{template_id}/favorite")
async def toggle_favorite(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Toggle favorite status for a template."""
    result = await template_manager.toggle_favorite(
        user_id=current_user.user_id,
        template_id=template_id
    )

    return {
        "status": "success",
        "message": "Favorite toggled" if result["is_favorite"] else "Unfavorited",
        "data": result
    }


# ============================================
# TEMPLATE PREVIEW ENDPOINTS
# ============================================

@handle_exceptions()
@templates_router.post("/{template_id}/preview")
async def preview_existing_template(
    template_id: str,
    request: PreviewExistingTemplateRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Preview an existing template with placeholder substitution.
    Uses real data from contact/company/job or sample data.
    """
    template = await template_manager.get(template_id)

    preview = await template_renderer.preview_template_content(
        user_id=current_user.user_id,
        subject_template=template.subject_template,
        body_template=template.body_template,
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
        use_sample_data=request.use_sample_data
    )

    return {
        "status": "success",
        "data": {
            "template_id": template_id,
            "template_name": template.name,
            "subject": preview["subject"],
            "body": preview["body"]
        }
    }


@handle_exceptions()
@templates_router.post("/preview")
async def preview_template_content(
    request: PreviewTemplateRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Preview template content directly (before saving).
    Useful for "preview before save" functionality.
    """
    preview = await template_renderer.preview_template_content(
        user_id=current_user.user_id,
        subject_template=request.subject_template,
        body_template=request.body_template,
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
        use_sample_data=request.use_sample_data
    )

    return {
        "status": "success",
        "data": preview
    }


# ============================================
# TEMPLATE VALIDATION ENDPOINTS
# ============================================

@handle_exceptions()
@templates_router.post("/validate")
async def validate_template(
    request: PreviewTemplateRequest
) -> Dict[str, Any]:
    """
    Validate template placeholders without saving.
    Returns validation result with any invalid placeholders.
    """
    result = template_renderer.validate_template_placeholders(
        subject_template=request.subject_template,
        body_template=request.body_template
    )

    return {
        "status": "success",
        "data": result
    }


# ============================================
# SEQUENCE ENDPOINTS
# ============================================


@handle_exceptions()
@outreach_router.get("/sequence-templates")
async def get_sequence_templates(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get available sequence templates."""
    return {"templates": sequence_manager.get_available_templates()}


@handle_exceptions()
@outreach_router.get("/companies/{company_id}/sequence")
async def get_sequence(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get the sequence for a company with all enrollments.

    Returns sequence configuration, enrollments, and stats.
    """
    result = await sequence_manager.get_sequence_with_enrollments(
        user_id=current_user.user_id,
        company_id=company_id,
    )
    if not result:
        return {"sequence": None}
    return result


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence")
async def create_sequence(
    company_id: str,
    request: CreateSequenceRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Create a new sequence for a company.

    Choose a template and personalization level.
    """
    sequence = await sequence_manager.create_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
        request=request,
    )
    return {"sequence": sequence.model_dump()}


@handle_exceptions()
@outreach_router.put("/companies/{company_id}/sequence")
async def update_sequence(
    company_id: str,
    request: UpdateSequenceRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update sequence steps or personalization level."""
    sequence = await sequence_manager.update_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
        request=request,
    )
    return {"sequence": sequence.model_dump()}


@handle_exceptions()
@outreach_router.delete("/companies/{company_id}/sequence")
async def delete_sequence(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a sequence and all enrollments."""
    await sequence_manager.delete_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
    )
    return {"status": "success", "message": "Sequence deleted"}


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/activate")
async def activate_sequence(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Activate the sequence and generate initial drafts."""
    result = await sequence_manager.activate_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
    )
    return {
        "sequence": result["sequence"].model_dump(),
        "drafts_generated": result["drafts_generated"],
    }


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/pause")
async def pause_sequence(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Pause the sequence (stop draft generation)."""
    sequence = await sequence_manager.pause_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
    )
    return {"sequence": sequence.model_dump()}


# ============================================
# ENROLLMENT ENDPOINTS
# ============================================


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/enroll")
async def enroll_contacts(
    company_id: str,
    request: EnrollContactsRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Enroll contacts in the sequence.

    Contacts will start receiving emails according to the sequence steps.
    """
    result = await sequence_manager.enroll_contacts(
        user_id=current_user.user_id,
        company_id=company_id,
        contact_ids=request.contact_ids,
    )
    return result


@handle_exceptions()
@outreach_router.delete("/companies/{company_id}/sequence/enrollments/{enrollment_id}")
async def unenroll_contact(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Remove a contact from the sequence."""
    await sequence_manager.unenroll_contact(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )
    return {"status": "success", "message": "Contact unenrolled"}


@handle_exceptions()
@outreach_router.get("/companies/{company_id}/sequence/enrollments/{enrollment_id}")
async def get_enrollment(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get enrollment details with contact info."""
    result = await sequence_manager.get_enrollment(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )
    if not result:
        raise ValidationException("Enrollment not found")
    return result


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/enrollments/{enrollment_id}/pause")
async def pause_enrollment(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Pause an enrollment (stop sending to this contact)."""
    enrollment = await sequence_manager.pause_enrollment(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )
    return {"enrollment": enrollment.model_dump()}


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/enrollments/{enrollment_id}/resume")
async def resume_enrollment(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Resume a paused enrollment."""
    enrollment = await sequence_manager.resume_enrollment(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )
    return {"enrollment": enrollment.model_dump()}


# ============================================
# DRAFT MANAGEMENT ENDPOINTS
# ============================================


@handle_exceptions()
@outreach_router.get("/companies/{company_id}/sequence/enrollments/{enrollment_id}/draft")
async def get_draft(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get the pending draft or response for an enrollment.

    Returns draft content, contact info, and step info.
    For responded enrollments, returns the response message instead.
    Draft is stored in email_messages table (unified storage).
    """
    result = await sequence_manager.get_enrollment(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )
    if not result:
        raise ValidationException("Enrollment not found")

    # For responded enrollments, return the response
    if result.get("response"):
        response = result["response"]
        return {
            "response": {
                "from_email": response["from_email"],
                "subject": response["subject"],
                "body": response["body_text"],
                "received_at": response["received_at"],
            },
            "contact": result["contact"],
            "step_info": result["step_info"],
            "status": result["status"],
        }

    # Draft is now stored in messages table, accessed via result["draft"]
    if not result.get("draft"):
        raise ValidationException("No draft available for this enrollment")

    draft = result["draft"]
    return {
        "draft": {
            "subject": draft["subject"],
            "body": draft["body_text"],
            "generated_at": draft["updated_at"],
        },
        "contact": result["contact"],
        "step_info": result["step_info"],
        "status": result["status"],
    }


@handle_exceptions()
@outreach_router.put("/companies/{company_id}/sequence/enrollments/{enrollment_id}/draft")
async def update_draft(
    company_id: str,
    enrollment_id: str,
    request: UpdateDraftRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update the draft content (save user edits).
    """
    await sequence_manager.update_enrollment_draft(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
        subject=request.subject,
        body=request.body,
    )
    return {"status": "success", "message": "Draft updated"}


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/enrollments/{enrollment_id}/skip")
async def skip_step(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Skip the current step and advance to next.

    Does not send any email.
    """
    return await sequence_manager.advance_enrollment(
        enrollment_id=enrollment_id,
        reason=AdvanceReason.SKIP,
    )


@handle_exceptions()
@outreach_router.post("/companies/{company_id}/sequence/enrollments/{enrollment_id}/regenerate")
async def regenerate_draft(
    company_id: str,
    enrollment_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Regenerate the draft for an enrollment.

    Useful if user wants a fresh draft.
    """
    return await sequence_manager.regenerate_enrollment_draft(
        user_id=current_user.user_id,
        company_id=company_id,
        enrollment_id=enrollment_id,
    )


# ============================================
# NOTIFICATION ENDPOINTS
# ============================================


@handle_exceptions()
@outreach_router.get("/notifications")
async def get_notifications(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get notification counts for the user.

    Returns counts for pending drafts, needs reply, etc.
    """
    return await sequence_manager.get_notification_counts(
        current_user.user_id
    )


@handle_exceptions()
@outreach_router.get("/notifications/by-company")
async def get_notifications_by_company(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get notification counts grouped by company.

    Returns a dict mapping company_id to notification counts.
    Used for displaying badges on company cards.
    """
    counts = await sequence_manager.get_notification_counts_by_company(
        current_user.user_id
    )
    return {"status": "success", "data": counts}
