"""
Outreach API Routes - V2

Email/messaging infrastructure: templates, drafts, conversations.

Note: Sending emails is done via contact tracking routes
(/api/tracking/contacts/{id}/approve for sequence drafts,
/api/tracking/contacts/{id}/send for one-off).

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting_v2.api.response_handler import handle_exceptions
from melting_v2.core import email_operations
from melting_v2.core.auth.request_context import RequestContext
from melting_v2.core.auth.user_context import get_current_user
from melting_v2.core.exceptions import ResourceNotFoundException
from melting_v2.core.sequence_manager import (
    DEFAULT_SEQUENCE_TEMPLATES,
    sequence_manager,
)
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
    attach_resume: bool = False  # Attach user's resume when sending


class UpdateTemplateRequest(BaseModel):
    """Update template request"""

    name: Optional[str] = None
    body: Optional[str] = None
    subject: Optional[str] = None
    channel: Optional[str] = None
    category: Optional[str] = None
    attach_resume: Optional[bool] = None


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


class SetSequenceTemplateRequest(BaseModel):
    """Set sequence template preference for a step"""

    template_id: str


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
        attach_resume=request.attach_resume,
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
        attach_resume=request.attach_resume,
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
# SEQUENCE TEMPLATE PREFERENCES
# =============================================================================


@router.get("/sequence-templates")
@handle_exceptions
async def get_sequence_template_preferences(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get user's sequence template preferences.

    Returns each step with its configured template or default content.
    """
    prefs = await sequence_manager.get_sequence_template_preferences(current_user.user_id)

    # Build response with template details for each step
    result = []
    for default in DEFAULT_SEQUENCE_TEMPLATES:
        step_num = default["step"]
        template_id = prefs.get(str(step_num))

        step_data = {
            "step": step_num,
            "name": default["name"],
            "category": default["category"],
            "is_default": template_id is None,
        }

        if template_id:
            # User has customized this step - get their template
            try:
                template = await template_manager.get_template(
                    current_user.user_id, template_id
                )
                step_data["template"] = template
            except ResourceNotFoundException:
                # Template was deleted - show default
                step_data["is_default"] = True
                step_data["default_subject"] = default["subject"]
                step_data["default_body"] = default["body"]
                step_data["attach_resume"] = default["attach_resume"]
        else:
            # No preference set - show default content
            step_data["default_subject"] = default["subject"]
            step_data["default_body"] = default["body"]
            step_data["attach_resume"] = default["attach_resume"]

        result.append(step_data)

    return {
        "status": "success",
        "data": result,
    }


@router.put("/sequence-templates/{step_number}")
@handle_exceptions
async def set_sequence_template_preference(
    step_number: int,
    request: SetSequenceTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Set user's preferred template for a sequence step.

    This is a global preference - affects all future sequences.
    """
    # Verify template exists and belongs to user
    await template_manager.get_template(current_user.user_id, request.template_id)

    await sequence_manager.set_sequence_template_preference(
        user_id=current_user.user_id,
        step_number=step_number,
        template_id=request.template_id,
    )

    return {
        "status": "success",
        "message": f"Template preference set for step {step_number}",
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
    drafts = await email_operations.get_all_drafts(current_user.user_id)

    return {
        "status": "success",
        "data": drafts,
    }


@router.get("/drafts/{draft_id}")
@handle_exceptions
async def get_draft(
    draft_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a draft by ID."""
    try:
        draft = await email_operations.get_message(current_user.user_id, draft_id)
        if draft["status"] != "draft":
            return {"status": "success", "data": None}
        return {"status": "success", "data": draft}
    except ResourceNotFoundException:
        return {"status": "success", "data": None}


@router.patch("/drafts/{draft_id}")
@handle_exceptions
async def update_draft(
    draft_id: str,
    request: UpdateDraftRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Edit subject/body of an unsent draft before approval."""
    try:
        draft = await email_operations.update_draft(
            user_id=current_user.user_id,
            message_id=draft_id,
            subject=request.subject,
            body=request.body,
        )
        return {"status": "success", "data": draft}
    except ResourceNotFoundException:
        return {"status": "failed", "message": "Draft not found or cannot be edited"}


@router.delete("/drafts/{draft_id}")
@handle_exceptions
async def delete_draft(
    draft_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a draft."""
    deleted = await email_operations.delete_draft(current_user.user_id, draft_id)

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
    messages = await email_operations.get_conversation(
        user_id=current_user.user_id,
        contact_id=contact_id,
    )

    return {
        "status": "success",
        "data": messages,
    }


@router.get("/messages/{message_id}")
@handle_exceptions
async def get_message(
    message_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a single message by ID."""
    try:
        message = await email_operations.get_message(
            user_id=current_user.user_id,
            message_id=message_id,
        )
        return {"status": "success", "data": message}
    except ResourceNotFoundException:
        return {"status": "success", "data": None}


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
