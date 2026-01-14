"""API routes for pursuit orchestration.

These endpoints coordinate the pursuit flow - selecting jobs to track
and contacts to enroll when pursuing a company.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.user_context import get_current_user
from melting.core.company_lifecycle_manager import company_lifecycle_manager

router = APIRouter(prefix="/api/pursuit", tags=["pursuit"])


# =============================================================================
# Request Models
# =============================================================================


class StartPursuitRequest(BaseModel):
    """Request to start pursuing a company."""

    job_ids: Optional[List[str]] = None
    contact_ids: Optional[List[str]] = None
    template_type: str = "standard_outreach"
    personalization_level: str = "light"


class StopPursuitRequest(BaseModel):
    """Request to stop pursuing a company."""

    delete_sequence: bool = False


class AddFromHuntRequest(BaseModel):
    """Request to add jobs/contacts from hunt results."""

    job_ids: Optional[List[str]] = None
    contact_ids: Optional[List[str]] = None


# =============================================================================
# Pursuit Orchestration Endpoints
# =============================================================================


@router.post("/companies/{company_id}/start")
@handle_exceptions()
async def start_pursuit(
    company_id: str,
    request: StartPursuitRequest,
    user=Depends(get_current_user),
):
    """
    Start pursuing a company.

    Creates a sequence, optionally adds jobs to pipeline, and enrolls contacts.
    This is the main entry point for the pursuit flow.
    """
    result = await company_lifecycle_manager.start_pursuit(
        user_id=user.user_id,
        company_id=company_id,
        job_ids=request.job_ids,
        contact_ids=request.contact_ids,
        template_type=request.template_type,
        personalization_level=request.personalization_level,
    )
    return result


@router.get("/companies/{company_id}/status")
@handle_exceptions()
async def get_pursuit_status(
    company_id: str,
    user=Depends(get_current_user),
):
    """
    Get pursuit status for a company.

    Returns combined view of pursuit active status, jobs, and sequence.
    """
    result = await company_lifecycle_manager.get_pursuit_status(
        user_id=user.user_id,
        company_id=company_id,
    )
    return result


@router.post("/companies/{company_id}/stop")
@handle_exceptions()
async def stop_pursuit(
    company_id: str,
    request: StopPursuitRequest,
    user=Depends(get_current_user),
):
    """
    Stop pursuing a company.

    Jobs remain tracked. Optionally deletes the sequence.
    """
    result = await company_lifecycle_manager.stop_pursuit(
        user_id=user.user_id,
        company_id=company_id,
        delete_sequence=request.delete_sequence,
    )
    return result


@router.post("/companies/{company_id}/add")
@handle_exceptions()
async def add_from_hunt(
    company_id: str,
    request: AddFromHuntRequest,
    user=Depends(get_current_user),
):
    """
    Add jobs and contacts from hunt results to pursuit.

    If not already pursuing, starts pursuit.
    """
    result = await company_lifecycle_manager.add_from_hunt(
        user_id=user.user_id,
        company_id=company_id,
        job_ids=request.job_ids,
        contact_ids=request.contact_ids,
    )
    return result


# =============================================================================
# User-Level Pursuit Endpoints
# =============================================================================


@router.get("/active")
@handle_exceptions()
async def get_pursued_companies(user=Depends(get_current_user)):
    """
    Get all companies user is actively pursuing.

    Returns summary for dashboard/overview.
    """
    companies = await company_lifecycle_manager.get_pursued_companies(user.user_id)
    return {"companies": companies}
