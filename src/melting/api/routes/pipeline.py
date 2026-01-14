"""API routes for pipeline statistics, dashboard data, and job tracking."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.job_lifecycle_manager import (
    AddJobActivityRequest,
    job_lifecycle_manager,
)
from melting.core.users.user_manager import user_manager

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


# =============================================================================
# Request Models
# =============================================================================


class AddJobsToPipelineRequest(BaseModel):
    """Request to add jobs to pipeline."""

    job_ids: List[str]
    source: str = "manual"


class ScheduleInterviewRequest(BaseModel):
    """Request to schedule an interview."""

    interview_datetime: datetime
    interview_type: str = "phone"
    interviewer: Optional[str] = None
    notes: Optional[str] = None


class TrackJobRequest(BaseModel):
    """Request to track a single job."""

    status: Optional[str] = "interested"
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class UpdateJobTrackingRequest(BaseModel):
    """Request to update job tracking."""

    status: Optional[str] = None
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


# =============================================================================
# Pipeline Stats
# =============================================================================


@handle_exceptions()
@router.get("/stats")
async def get_pipeline_stats(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get aggregated pipeline statistics for the current user.

    Returns counts by status for companies, jobs, contacts, and messages,
    plus recent activity (10 items).
    """
    stats = await user_manager.get_dashboard_stats(current_user.user_id)

    return {
        "status": "success",
        "data": stats,
    }


# =============================================================================
# Job Pipeline Endpoints
# =============================================================================


@router.get("/companies/{company_id}/jobs")
@handle_exceptions()
async def get_tracked_jobs(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get all jobs tracked for this company with pipeline info.

    Returns jobs with status, priority, recent activities.
    """
    jobs = await job_lifecycle_manager.get_tracked_jobs_for_company(
        user_id=current_user.user_id,
        company_id=company_id,
    )
    return {"status": "success", "jobs": jobs}


@router.post("/companies/{company_id}/jobs")
@handle_exceptions()
async def add_jobs_to_pipeline(
    company_id: str,
    request: AddJobsToPipelineRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Add jobs to the user's pipeline.

    Args:
        job_ids: List of job IDs to add
        source: Source of addition ("manual", "hunt")
    """
    result = await job_lifecycle_manager.add_jobs_to_pipeline(
        user_id=current_user.user_id,
        company_id=company_id,
        job_ids=request.job_ids,
        source=request.source,
    )
    return {"status": "success", **result}


@router.patch("/companies/{company_id}/jobs/{job_id}")
@handle_exceptions()
async def update_job(
    company_id: str,
    job_id: str,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    interview_date: Optional[datetime] = None,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update a tracked job's status or pipeline fields.

    Updating status creates an activity record automatically.
    """
    result = {}

    # Update status if provided
    if status:
        result = await job_lifecycle_manager.update_job_status(
            user_id=current_user.user_id,
            job_id=job_id,
            new_status=status,
        )

    # Update other fields if provided
    updates = {}
    if priority:
        updates["priority"] = priority
    if interview_date:
        updates["interview_date"] = interview_date

    if updates:
        result = await job_lifecycle_manager.update_job_pipeline_fields(
            user_id=current_user.user_id,
            job_id=job_id,
            updates=updates,
        )

    return {"status": "success", "job": result}


@router.delete("/companies/{company_id}/jobs/{job_id}")
@handle_exceptions()
async def remove_job_from_pipeline(
    company_id: str,
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Remove a job from the user's pipeline."""
    await job_lifecycle_manager.remove_job_from_pipeline(
        user_id=current_user.user_id,
        job_id=job_id,
    )
    return {"status": "success", "message": "Job removed from pipeline"}


@router.post("/companies/{company_id}/jobs/{job_id}/activities")
@handle_exceptions()
async def add_job_activity(
    company_id: str,
    job_id: str,
    request: AddJobActivityRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Add an activity to a job's timeline.

    Activity types: note_added, interview_scheduled, interview_completed,
    follow_up_sent, etc.
    """
    activity = await job_lifecycle_manager.add_job_activity(
        user_id=current_user.user_id,
        job_id=job_id,
        request=request,
    )
    return {
        "status": "success",
        "activity": {
            "id": activity.id,
            "activity_type": activity.activity_type,
            "details": activity.details,
            "created_at": activity.created_at.isoformat(),
        },
    }


@router.get("/companies/{company_id}/jobs/{job_id}/timeline")
@handle_exceptions()
async def get_job_timeline(
    company_id: str,
    job_id: str,
    limit: int = 50,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get the activity timeline for a job.

    Returns activities in reverse chronological order (newest first).
    """
    activities = await job_lifecycle_manager.get_job_timeline(
        user_id=current_user.user_id,
        job_id=job_id,
        limit=limit,
    )
    return {
        "status": "success",
        "activities": [
            {
                "id": a.id,
                "activity_type": a.activity_type,
                "details": a.details,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
    }


@router.post("/companies/{company_id}/jobs/{job_id}/interview")
@handle_exceptions()
async def schedule_interview(
    company_id: str,
    job_id: str,
    request: ScheduleInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Schedule an interview for a job.

    Automatically updates job status to "interviewing" if not already.
    """
    activity = await job_lifecycle_manager.schedule_interview(
        user_id=current_user.user_id,
        job_id=job_id,
        interview_datetime=request.interview_datetime,
        interview_type=request.interview_type,
        interviewer=request.interviewer,
        notes=request.notes,
    )
    return {
        "status": "success",
        "activity": {
            "id": activity.id,
            "activity_type": activity.activity_type,
            "details": activity.details,
        },
    }


# =============================================================================
# Job Tracking Endpoints (Job-scoped)
# =============================================================================


@router.get("/jobs/tracked")
@handle_exceptions()
async def get_all_tracked_jobs(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get all jobs user is tracking across all companies."""
    jobs = await job_lifecycle_manager.get_all_tracked_jobs(
        user_id=current_user.user_id,
        status=status,
    )
    return {"status": "success", "data": jobs}


@router.post("/jobs/{job_id}/track")
@handle_exceptions()
async def track_job(
    job_id: str,
    request: TrackJobRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Track a job for the current user."""
    tracking = await job_lifecycle_manager.track_job(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
        notes=request.notes,
        applied_at=request.applied_at,
    )
    return {
        "status": "success",
        "message": "Job tracked successfully",
        "data": tracking,
    }


@router.delete("/jobs/{job_id}/track")
@handle_exceptions()
async def untrack_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Stop tracking a job."""
    await job_lifecycle_manager.untrack_job(
        user_id=current_user.user_id,
        job_id=job_id,
    )
    return {"status": "success", "message": "Job untracked successfully"}


@router.put("/jobs/{job_id}/track")
@handle_exceptions()
async def update_job_tracking(
    job_id: str,
    request: UpdateJobTrackingRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update job tracking status, notes, or applied_at."""
    result = None

    # Status changes go through update_job_status (creates activity)
    if request.status:
        result = await job_lifecycle_manager.update_job_status(
            user_id=current_user.user_id,
            job_id=job_id,
            new_status=request.status,
        )

    # Metadata updates (notes, applied_at) don't create activity
    if request.notes is not None or request.applied_at is not None:
        result = await job_lifecycle_manager.update_job_metadata(
            user_id=current_user.user_id,
            job_id=job_id,
            notes=request.notes,
            applied_at=request.applied_at,
        )

    return {
        "status": "success",
        "message": "Job tracking updated successfully",
        "data": result,
    }
