"""
Sequence API Routes - V2

Outreach sequences: company-scoped campaign templates.

Sequences define the steps and timing for automated outreach.
One sequence per user+company.

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.outreach.outreach_manager import outreach_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class SequenceStep(BaseModel):
    """Sequence step configuration"""

    step_number: int
    delay_days: int
    template_id: Optional[str] = None
    description: Optional[str] = None


class CreateSequenceRequest(BaseModel):
    """Create sequence request"""

    name: str = "Outreach Sequence"
    steps: List[SequenceStep]
    status: str = "draft"  # draft, active, paused


class UpdateSequenceRequest(BaseModel):
    """Update sequence request"""

    name: Optional[str] = None
    steps: Optional[List[SequenceStep]] = None
    status: Optional[str] = None  # draft, active, paused, completed


# =============================================================================
# SEQUENCE CRUD BY COMPANY
# =============================================================================


@router.get("/company/{company_id}")
@handle_exceptions
async def get_sequence_for_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get the sequence for a company (one per user+company)."""
    sequence = await outreach_manager.get_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": sequence,  # May be None if no sequence exists
    }


@router.post("/company/{company_id}")
@handle_exceptions
async def create_sequence_for_company(
    company_id: str,
    request: CreateSequenceRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a sequence for a company."""
    # Convert Pydantic models to dicts for storage
    steps_dicts = [step.model_dump() for step in request.steps]

    sequence = await outreach_manager.create_sequence(
        user_id=current_user.user_id,
        company_id=company_id,
        name=request.name,
        steps=steps_dicts,
        status=request.status,
    )

    return {
        "status": "success",
        "message": "Sequence created",
        "data": sequence,
    }


# =============================================================================
# SEQUENCE CRUD BY ID
# =============================================================================


@router.get("/{sequence_id}")
@handle_exceptions
async def get_sequence(
    sequence_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a sequence by ID."""
    sequence = await outreach_manager.get_sequence_by_id(
        sequence_id=sequence_id,
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "data": sequence,
    }


@router.patch("/{sequence_id}")
@handle_exceptions
async def update_sequence(
    sequence_id: str,
    request: UpdateSequenceRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update sequence (name, steps, status)."""
    # Convert Pydantic models to dicts if steps provided
    steps_dicts = None
    if request.steps is not None:
        steps_dicts = [step.model_dump() for step in request.steps]

    sequence = await outreach_manager.update_sequence(
        sequence_id=sequence_id,
        user_id=current_user.user_id,
        name=request.name,
        steps=steps_dicts,
        status=request.status,
    )

    return {
        "status": "success",
        "data": sequence,
    }


@router.delete("/{sequence_id}")
@handle_exceptions
async def delete_sequence(
    sequence_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a sequence."""
    deleted = await outreach_manager.delete_sequence(
        sequence_id=sequence_id,
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "message": "Sequence deleted" if deleted else "Sequence not found",
    }


# =============================================================================
# STEP TEMPLATE MANAGEMENT
# =============================================================================


@router.delete("/{sequence_id}/steps/{step_number}/template")
@handle_exceptions
async def reset_step_template(
    sequence_id: str,
    step_number: int,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Reset a step's template to user preference or default.

    This is sequence-scoped - does NOT affect user's global preferences.
    Re-links the step to the template from user's preferences (or creates from default).
    """
    sequence = await outreach_manager.reset_step_template(
        user_id=current_user.user_id,
        sequence_id=sequence_id,
        step_number=step_number,
    )

    return {
        "status": "success",
        "message": f"Step {step_number} template reset",
        "data": sequence,
    }


# =============================================================================
# ENROLLMENTS
# =============================================================================


@router.get("/{sequence_id}/enrollments")
@handle_exceptions
async def get_enrolled_contacts(
    sequence_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get all contacts enrolled in a sequence."""
    contacts = await outreach_manager.get_enrolled_contacts(
        sequence_id=sequence_id,
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "data": contacts,
    }
