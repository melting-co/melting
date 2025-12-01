"""API routes for jobs"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.jobs import get_job_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class TrackJobRequest(BaseModel):
    status: Optional[str] = "interested"
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class UpdateJobTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None

@handle_exceptions()
@router.post("/{job_id}/track")
async def track_job(
    job_id: str,
    request: TrackJobRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a job for the current user"""
    job_manager = get_job_manager()
    tracking = await job_manager.track_job(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
        notes=request.notes,
        applied_at=request.applied_at
    )

    return {
        "status": "success",
        "message": "Job tracked successfully",
        "data": tracking
    }


@handle_exceptions()
@router.delete("/{job_id}/track")
async def untrack_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a job"""
    job_manager = get_job_manager()
    await job_manager.untrack_job(
        user_id=current_user.user_id,
        job_id=job_id
    )

    return {
        "status": "success",
        "message": "Job untracked successfully"
    }


@handle_exceptions()
@router.put("/{job_id}/track")
async def update_job_tracking(
    job_id: str,
    request: UpdateJobTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update job tracking status, notes, or applied_at"""
    job_manager = get_job_manager()
    tracking = await job_manager.update_job_tracking(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
        notes=request.notes,
        applied_at=request.applied_at
    )

    return {
        "status": "success",
        "message": "Job tracking updated successfully",
        "data": tracking
    }


@handle_exceptions()
@router.get("/tracked/list")
async def get_tracked_jobs(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all jobs user is tracking"""
    job_manager = get_job_manager()
    jobs = await job_manager.get_tracked_jobs(
        user_id=current_user.user_id,
        status=status
    )

    return {
        "status": "success",
        "data": jobs
    }