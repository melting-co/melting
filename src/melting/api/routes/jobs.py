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


class CreateJobRequest(BaseModel):
    company_id: str
    title: str
    application_url: str
    location: Optional[str] = None
    role_type: Optional[str] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None


class BulkUpsertJobsRequest(BaseModel):
    jobs: List[Dict[str, Any]]


@handle_exceptions()
@router.get("/{job_id}")
async def get_job(job_id: str) -> Dict[str, Any]:
    """Get job by ID"""
    job_manager = get_job_manager()
    job = await job_manager.get_job(job_id)

    return {
        "status": "success",
        "data": job
    }


@handle_exceptions()
@router.post("/search")
async def search_jobs(
    company_id: Optional[str] = None,
    title: Optional[str] = None,
    location: Optional[str] = None,
    role_type: Optional[str] = None,
    is_active: bool = True,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """Search jobs with filters"""
    job_manager = get_job_manager()
    result = await job_manager.search_jobs(
        company_id=company_id,
        title=title,
        location=location,
        role_type=role_type,
        is_active=is_active,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.post("")
async def create_job(request: CreateJobRequest) -> Dict[str, Any]:
    """Create new job"""
    job_manager = get_job_manager()
    job = await job_manager.create_job(**request.model_dump())

    return {
        "status": "success",
        "message": "Job created successfully",
        "data": job
    }


@handle_exceptions()
@router.post("/bulk")
async def bulk_upsert_jobs(request: BulkUpsertJobsRequest) -> Dict[str, Any]:
    """Bulk upsert jobs (insert or update if exists)"""
    job_manager = get_job_manager()
    result = await job_manager.bulk_upsert_jobs(request.jobs)

    return {
        "status": "success",
        "message": f"Successfully upserted {result['count']} jobs",
        "data": result
    }


@handle_exceptions()
@router.post("/{job_id}/deactivate")
async def deactivate_job(job_id: str) -> Dict[str, Any]:
    """Mark job as inactive"""
    job_manager = get_job_manager()
    job = await job_manager.deactivate_job(job_id)

    return {
        "status": "success",
        "message": "Job deactivated successfully",
        "data": job
    }


# ============================================
# JOB TRACKING ENDPOINTS
# ============================================

class TrackJobRequest(BaseModel):
    status: Optional[str] = "interested"
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class UpdateJobTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class MarkJobAppliedRequest(BaseModel):
    applied_at: Optional[datetime] = None
    notes: Optional[str] = None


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
@router.post("/{job_id}/apply")
async def mark_job_applied(
    job_id: str,
    request: MarkJobAppliedRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Mark a job as applied"""
    job_manager = get_job_manager()
    tracking = await job_manager.mark_job_applied(
        user_id=current_user.user_id,
        job_id=job_id,
        applied_at=request.applied_at,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Job marked as applied",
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


@handle_exceptions()
@router.get("/{job_id}/tracking")
async def get_job_tracking_status(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get tracking status for a specific job"""
    from melting.core.exceptions import ResourceNotFoundException

    job_manager = get_job_manager()
    tracking = await job_manager.get_job_tracking_status(
        user_id=current_user.user_id,
        job_id=job_id
    )

    if not tracking:
        raise ResourceNotFoundException("Job is not being tracked")

    return {
        "status": "success",
        "data": tracking
    }
