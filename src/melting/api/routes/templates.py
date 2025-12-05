"""API routes for email templates"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.message_manager import MessageManager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/templates", tags=["templates"])


def get_message_manager() -> MessageManager:
    """Get MessageManager instance"""
    return MessageManager()


# ============================================
# REQUEST MODELS
# ============================================

class CreateTemplateRequest(BaseModel):
    name: str
    subject_template: str
    body_template: str
    description: Optional[str] = None
    category: str = "general"
    is_system: bool = False  # If True, create as platform template (admin only)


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
# LIST ENDPOINTS
# ============================================

@handle_exceptions()
@router.get("")
async def list_templates(
    category: Optional[str] = None,
    favorites_only: bool = False,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    List all templates for the current user.
    Returns both user-created templates and system templates (excluding hidden).
    """
    result = await manager.list_all_templates(
        user_id=current_user.user_id,
        category=category,
        favorites_only=favorites_only,
        search=search,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.get("/placeholders")
async def get_placeholders(
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """Get list of available placeholders with descriptions and sample values."""
    placeholders = manager.get_available_placeholders()

    return {
        "status": "success",
        "data": {
            "placeholders": placeholders
        }
    }


@handle_exceptions()
@router.get("/categories")
async def get_categories(
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """Get list of allowed template categories."""
    categories = manager.get_template_categories()

    return {
        "status": "success",
        "data": {
            "categories": categories
        }
    }


# ============================================
# CRUD ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("")
async def create_template(
    request: CreateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Create a new template.
    Admins can create platform templates by setting is_system=True.
    """
    template = await manager.create_user_template(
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
@router.get("/{template_id}")
async def get_template(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """Get a specific template by ID."""
    template = await manager.get_template(template_id)

    return {
        "status": "success",
        "data": template
    }


@handle_exceptions()
@router.put("/{template_id}")
async def update_template(
    template_id: str,
    request: UpdateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Update a template.
    Users can update their own templates.
    Admins can update system templates.
    """
    template = await manager.update_user_template(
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
@router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    response: Response,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Delete a user template or hide a system template.
    - User templates: Actually deleted (soft delete)
    - System templates: Hidden from user's view
    """
    result = await manager.delete_or_hide_template(
        user_id=current_user.user_id,
        template_id=template_id
    )

    # Set appropriate status code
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
@router.post("/{template_id}/duplicate")
async def duplicate_template(
    template_id: str,
    request: DuplicateTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """Duplicate a template into user's own templates."""
    template = await manager.duplicate_template(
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
@router.patch("/{template_id}/favorite")
async def toggle_favorite(
    template_id: str,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """Toggle favorite status for a template."""
    result = await manager.toggle_template_favorite(
        user_id=current_user.user_id,
        template_id=template_id
    )

    return {
        "status": "success",
        "message": "Favorite toggled" if result["is_favorite"] else "Unfavorited",
        "data": result
    }


# ============================================
# PREVIEW ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("/{template_id}/preview")
async def preview_existing_template(
    template_id: str,
    request: PreviewExistingTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Preview an existing template with placeholder substitution.
    Uses real data from contact/company/job or sample data.
    """
    # Get the template first
    template = await manager.get_template(template_id)

    # Preview with the template content
    preview = await manager.preview_template_content(
        user_id=current_user.user_id,
        subject_template=template["subject_template"],
        body_template=template["body_template"],
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
        use_sample_data=request.use_sample_data
    )

    return {
        "status": "success",
        "data": {
            "template_id": template_id,
            "template_name": template["name"],
            "subject": preview["subject"],
            "body": preview["body"]
        }
    }


@handle_exceptions()
@router.post("/preview")
async def preview_template_content(
    request: PreviewTemplateRequest,
    current_user: RequestContext = Depends(get_current_user),
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Preview template content directly (before saving).
    Useful for "preview before save" functionality.
    """
    preview = await manager.preview_template_content(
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
# VALIDATION ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("/validate")
async def validate_template(
    request: PreviewTemplateRequest,
    manager: MessageManager = Depends(get_message_manager)
) -> Dict[str, Any]:
    """
    Validate template placeholders without saving.
    Returns validation result with any invalid placeholders.
    """
    result = manager.validate_template_placeholders(
        subject_template=request.subject_template,
        body_template=request.body_template
    )

    return {
        "status": "success",
        "data": result
    }
