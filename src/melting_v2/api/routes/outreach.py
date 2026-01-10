"""
Outreach API Routes - V2

Email/messaging infrastructure: templates, drafts, conversations.

Note: Sending emails is done via contact tracking routes
(/api/tracking/contacts/{id}/approve for sequence drafts,
/api/tracking/contacts/{id}/send for one-off).

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting_v2.api.response_handler import handle_exceptions
from melting_v2.core.auth.request_context import RequestContext
from melting_v2.core.auth.user_context import get_current_user
from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao
from melting_v2.core.template_manager import template_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class CreateTemplateRequest(BaseModel):
    """Create template request"""

    name: str
    body: str
    subject: Optional[str] = None
    channel: str = "email"  # email, linkedin, sms
    category: Optional[str] = None  # initial, follow_up, final, custom


class UpdateTemplateRequest(BaseModel):
    """Update template request"""

    name: Optional[str] = None
    body: Optional[str] = None
    subject: Optional[str] = None
    channel: Optional[str] = None
    category: Optional[str] = None


class PreviewTemplateRequest(BaseModel):
    """Preview template with real data"""

    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


class PreviewContentRequest(BaseModel):
    """Preview template content (without saving)"""

    subject_template: str
    body_template: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    use_sample_data: bool = False


class ValidatePlaceholdersRequest(BaseModel):
    """Validate placeholders in template content"""

    subject_template: str = ""
    body_template: str


class UpdateDraftRequest(BaseModel):
    """Update draft content"""

    subject: Optional[str] = None
    body: Optional[str] = None


# =============================================================================
# TEMPLATES
# =============================================================================


@router.get("/templates")
@handle_exceptions
async def list_templates(
    channel: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List user's templates with optional filters."""
    templates = await template_manager.list_templates(
        user_id=current_user.user_id,
        channel=channel,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": templates,
    }


@router.get("/templates/placeholders")
@handle_exceptions
async def get_available_placeholders(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get list of available template placeholders."""
    placeholders = template_manager.get_available_placeholders()

    return {
        "status": "success",
        "data": placeholders,
    }


@router.post("/templates")
@handle_exceptions
async def create_template(
    request: CreateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a new template."""
    template = await template_manager.create_template(
        user_id=current_user.user_id,
        name=request.name,
        body=request.body,
        subject=request.subject,
        channel=request.channel,
        category=request.category,
    )

    return {
        "status": "success",
        "message": "Template created",
        "data": template,
    }


@router.get("/templates/{template_id}")
@handle_exceptions
async def get_template(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a template by ID."""
    template = await template_manager.get_template(
        user_id=current_user.user_id,
        template_id=template_id,
    )

    return {
        "status": "success",
        "data": template,
    }


@router.patch("/templates/{template_id}")
@handle_exceptions
async def update_template(
    template_id: str,
    request: UpdateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update a template."""
    template = await template_manager.update_template(
        user_id=current_user.user_id,
        template_id=template_id,
        name=request.name,
        body=request.body,
        subject=request.subject,
        channel=request.channel,
        category=request.category,
    )

    return {
        "status": "success",
        "data": template,
    }


@router.delete("/templates/{template_id}")
@handle_exceptions
async def delete_template(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a template."""
    deleted = await template_manager.delete_template(
        user_id=current_user.user_id,
        template_id=template_id,
    )

    return {
        "status": "success",
        "message": "Template deleted" if deleted else "Template not found",
    }


@router.post("/templates/{template_id}/preview")
@handle_exceptions
async def preview_template(
    template_id: str,
    request: PreviewTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Render a template with variable substitution."""
    rendered = await template_manager.render_template(
        user_id=current_user.user_id,
        template_id=template_id,
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
    )

    return {
        "status": "success",
        "data": rendered,
    }


@router.post("/templates/{template_id}/duplicate")
@handle_exceptions
async def duplicate_template(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Duplicate a template."""
    template = await template_manager.duplicate_template(
        user_id=current_user.user_id,
        template_id=template_id,
    )

    return {
        "status": "success",
        "message": "Template duplicated",
        "data": template,
    }


# =============================================================================
# TEMPLATE PREVIEW (WITHOUT SAVE)
# =============================================================================


@router.post("/templates/preview-content")
@handle_exceptions
async def preview_template_content(
    request: PreviewContentRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Preview template content without saving."""
    rendered = await template_manager.preview_template(
        user_id=current_user.user_id,
        subject_template=request.subject_template,
        body_template=request.body_template,
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
        use_sample_data=request.use_sample_data,
    )

    return {
        "status": "success",
        "data": rendered,
    }


@router.post("/templates/validate")
@handle_exceptions
async def validate_placeholders(
    request: ValidatePlaceholdersRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Validate placeholders in template content."""
    result = template_manager.validate_placeholders(
        subject_template=request.subject_template,
        body_template=request.body_template,
    )

    return {
        "status": "success",
        "data": result,
    }


# =============================================================================
# DRAFTS
# =============================================================================


@router.get("/drafts")
@handle_exceptions
async def list_drafts(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get all pending drafts for the user."""
    drafts = await outreach_messages_dao.get_drafts_for_user(current_user.user_id)

    return {
        "status": "success",
        "data": [_message_to_dict(d) for d in drafts],
    }


@router.get("/drafts/{draft_id}")
@handle_exceptions
async def get_draft(
    draft_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a draft by ID."""
    draft = await outreach_messages_dao.get_by_id_and_user(draft_id, current_user.user_id)

    if not draft or draft.status != "draft":
        return {
            "status": "success",
            "data": None,
        }

    return {
        "status": "success",
        "data": _message_to_dict(draft),
    }


@router.patch("/drafts/{draft_id}")
@handle_exceptions
async def update_draft(
    draft_id: str,
    request: UpdateDraftRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Edit subject/body of an unsent draft before approval."""
    draft = await outreach_messages_dao.update_content(
        message_id=draft_id,
        user_id=current_user.user_id,
        subject=request.subject,
        body=request.body,
    )

    if not draft:
        return {
            "status": "failed",
            "message": "Draft not found or cannot be edited",
        }

    return {
        "status": "success",
        "data": _message_to_dict(draft),
    }


@router.delete("/drafts/{draft_id}")
@handle_exceptions
async def delete_draft(
    draft_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a draft."""
    deleted = await outreach_messages_dao.delete(draft_id, current_user.user_id)

    return {
        "status": "success",
        "message": "Draft deleted" if deleted else "Draft not found",
    }


# =============================================================================
# CONVERSATIONS
# =============================================================================


@router.get("/conversations")
@handle_exceptions
async def get_conversations(
    contact_id: str = Query(..., description="Contact ID is required"),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get message history with a contact."""
    messages = await outreach_messages_dao.get_conversation_with_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "data": [_message_to_dict(m) for m in messages],
    }


@router.get("/messages/{message_id}")
@handle_exceptions
async def get_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a single message by ID."""
    message = await outreach_messages_dao.get_by_id_and_user(
        message_id=message_id,
        user_id=current_user.user_id,
    )

    if not message:
        return {
            "status": "success",
            "data": None,
        }

    return {
        "status": "success",
        "data": _message_to_dict(message),
    }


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
