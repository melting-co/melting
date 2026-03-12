"""Interview Tracking API Routes."""

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.interview_manager import interview_manager

router = APIRouter()


class ScheduleInterviewRequest(BaseModel):
    company_id: str
    scheduled_at: datetime
    interview_type: str
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    duration_minutes: int = 60
    location: Optional[str] = None
    round_number: int = 1
    prep_notes: Optional[str] = None


class CompleteInterviewRequest(BaseModel):
    outcome: str
    outcome_notes: Optional[str] = None
    notes: Optional[str] = None


class CancelInterviewRequest(BaseModel):
    reason: Optional[str] = None


class UpdateInterviewRequest(BaseModel):
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    location: Optional[str] = None
    prep_notes: Optional[str] = None
    notes: Optional[str] = None


class UpdateNotesRequest(BaseModel):
    prep_notes: Optional[str] = None
    notes: Optional[str] = None


@router.post("")
@handle_exceptions
async def schedule_interview(
    request: ScheduleInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await interview_manager.schedule(
        user_id=current_user.user_id,
        company_id=request.company_id,
        scheduled_at=request.scheduled_at,
        interview_type=request.interview_type,
        job_id=request.job_id,
        contact_id=request.contact_id,
        duration_minutes=request.duration_minutes,
        location=request.location,
        round_number=request.round_number,
        prep_notes=request.prep_notes,
    )
    return {"status": "success", "data": result}


@router.get("/upcoming")
@handle_exceptions
async def get_upcoming_interviews(
    days: int = Query(14, ge=1, le=90),
    limit: int = Query(20, ge=1, le=100),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    results = await interview_manager.get_upcoming(
        user_id=current_user.user_id,
        days=days,
        limit=limit,
    )
    return {"status": "success", "data": results}


@router.get("/{interview_id}")
@handle_exceptions
async def get_interview(
    interview_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await interview_manager.get_interview(
        user_id=current_user.user_id,
        interview_id=interview_id,
    )
    return {"status": "success", "data": result}


@router.patch("/{interview_id}")
@handle_exceptions
async def update_interview(
    interview_id: str,
    request: UpdateInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await interview_manager.update(
        user_id=current_user.user_id,
        interview_id=interview_id,
        scheduled_at=request.scheduled_at,
        duration_minutes=request.duration_minutes,
        location=request.location,
        prep_notes=request.prep_notes,
        notes=request.notes,
    )
    return {"status": "success", "data": result}


@router.post("/{interview_id}/complete")
@handle_exceptions
async def complete_interview(
    interview_id: str,
    request: CompleteInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await interview_manager.complete(
        user_id=current_user.user_id,
        interview_id=interview_id,
        outcome=request.outcome,
        outcome_notes=request.outcome_notes,
        notes=request.notes,
    )
    return {"status": "success", "data": result}


@router.post("/{interview_id}/cancel")
@handle_exceptions
async def cancel_interview(
    interview_id: str,
    request: CancelInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    result = await interview_manager.cancel(
        user_id=current_user.user_id,
        interview_id=interview_id,
        reason=request.reason,
    )
    return {"status": "success", "data": result}


@router.patch("/{interview_id}/notes")
@handle_exceptions
async def update_notes(
    interview_id: str,
    request: UpdateNotesRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update interview notes."""
    result = await interview_manager.update_notes(
        user_id=current_user.user_id,
        interview_id=interview_id,
        prep_notes=request.prep_notes,
        notes=request.notes,
    )
    return {"status": "success", "data": result}
