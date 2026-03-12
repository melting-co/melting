"""
Job Tracking API Routes - V2

User's job pipeline: tracking, status workflow, interviews, offers, activities.

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.application_manager import application_manager
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.company_manager import company_manager
from melting.core.cover_letter_manager import cover_letter_manager
from melting.core.exceptions import ValidationException
from melting.core.interview_manager import interview_manager
from melting.core.job_tracking_manager import job_tracking_manager
from melting.core.resume_generator_manager import resume_generator_manager

router = APIRouter()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class TrackJobRequest(BaseModel):
    """Track job request"""

    job_id: str
    notes: Optional[str] = None


class UpdateStatusRequest(BaseModel):
    """Update job status request"""

    status: str  # saved, applied, interviewing, offer, rejected, withdrawn


class UpdateNotesRequest(BaseModel):
    """Update job notes request"""

    notes: str


class ScheduleInterviewRequest(BaseModel):
    """Schedule interview request"""

    interview_date: datetime
    interview_type: Optional[str] = None  # phone_screen, onsite, technical
    interviewer: Optional[str] = None


class CompleteInterviewRequest(BaseModel):
    """Complete interview request"""

    outcome: str  # positive, negative, neutral
    notes: Optional[str] = None


class RecordOfferRequest(BaseModel):
    """Record offer request"""

    salary: Optional[int] = None
    equity: Optional[str] = None
    bonus: Optional[int] = None
    deadline: Optional[datetime] = None


class AcceptOfferRequest(BaseModel):
    """Accept offer request"""

    start_date: Optional[datetime] = None


class DeclineOfferRequest(BaseModel):
    """Decline offer request"""

    reason: Optional[str] = None


class AddActivityRequest(BaseModel):
    """Add custom activity request"""

    activity_type: str
    title: str
    notes: Optional[str] = None
    contact_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


# =============================================================================
# JOB TRACKING CRUD
# =============================================================================


@router.post("")
@handle_exceptions
async def track_job(
    request: TrackJobRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Add job to user's pipeline."""
    tracking = await job_tracking_manager.track_job(
        user_id=current_user.user_id,
        job_id=request.job_id,
        notes=request.notes,
    )

    return {
        "status": "success",
        "message": "Job tracked",
        "data": tracking,
    }


@router.delete("/{job_id}")
@handle_exceptions
async def untrack_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Remove job from user's pipeline."""
    removed = await job_tracking_manager.untrack_job(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return {
        "status": "success",
        "message": "Job untracked" if removed else "Job was not tracked",
    }


@router.get("")
@handle_exceptions
async def get_tracked_jobs(
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List user's tracked jobs with optional filters."""
    result = await job_tracking_manager.get_tracked_jobs(
        user_id=current_user.user_id,
        company_id=company_id,
        status=status,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": result.model_dump(),
    }


@router.get("/stats")
@handle_exceptions
async def get_status_counts(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get counts of tracked jobs by status."""
    result = await job_tracking_manager.get_tracked_jobs(user_id=current_user.user_id)

    return {
        "status": "success",
        "data": result.status_counts,
    }


@router.get("/upcoming-interviews")
@handle_exceptions
async def get_upcoming_interviews(
    days_ahead: int = Query(7, ge=1, le=30),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get interviews scheduled in the next N days."""
    interviews = await interview_manager.get_upcoming(
        user_id=current_user.user_id,
        days=days_ahead,
    )

    return {
        "status": "success",
        "data": [i.model_dump() for i in interviews],
    }


@router.get("/pending-applications")
@handle_exceptions
async def get_pending_applications(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get jobs with draft applications ready to submit."""
    applications = await job_tracking_manager.get_pending_applications(
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "data": applications,
    }


@router.get("/activities")
@handle_exceptions
async def get_recent_activities(
    limit: int = Query(20, ge=1, le=100),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get recent activities across all tracked jobs."""
    activities = await job_tracking_manager.get_recent_activities(
        user_id=current_user.user_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": activities,
    }


@router.get("/cover-letters")
@handle_exceptions
async def get_cover_letters(
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List cover letters with job/company context (paginated)."""
    result = await cover_letter_manager.list_cover_letters(
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": result["items"],
        "total_count": result["total_count"],
    }


@router.get("/tailored-resumes")
@handle_exceptions
async def get_tailored_resumes(
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List tailored resumes with job/company context (paginated)."""
    result = await resume_generator_manager.list_tailored_resumes(
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )

    return {
        "status": "success",
        "data": result["items"],
        "total_count": result["total_count"],
    }


@router.get("/{job_id}/documents/resume")
@handle_exceptions
async def get_tailored_resume_document(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Response:
    """Download tailored resume as PDF bytes."""
    pdf_bytes, filename = await resume_generator_manager.get_resume_pdf_bytes(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{job_id}/documents/cover-letter")
@handle_exceptions
async def get_cover_letter_document(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Response:
    """Download cover letter as PDF bytes."""
    pdf_bytes, filename = await cover_letter_manager.get_cover_letter_pdf_bytes(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{job_id}")
@handle_exceptions
async def get_tracked_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get tracking record for a specific job."""
    tracking = await job_tracking_manager.get_tracked_job(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return {
        "status": "success",
        "data": tracking,
    }


# =============================================================================
# STATUS & NOTES
# =============================================================================


@router.patch("/{job_id}/status")
@handle_exceptions
async def update_status(
    job_id: str,
    request: UpdateStatusRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update job status (saved/applied/interviewing/offer/rejected/withdrawn)."""
    tracking = await job_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
    )

    return {
        "status": "success",
        "data": tracking,
    }


@router.patch("/{job_id}/notes")
@handle_exceptions
async def update_notes(
    job_id: str,
    request: UpdateNotesRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update job notes."""
    tracking = await job_tracking_manager.update_tracking(
        user_id=current_user.user_id,
        job_id=job_id,
        notes=request.notes,
    )

    return {
        "status": "success",
        "data": tracking,
    }


@router.post("/{job_id}/open-and-fill")
@handle_exceptions
async def open_and_fill(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Open job application in browser and auto-fill saved draft fields."""
    result = await application_manager.open_and_fill_draft(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return {
        "status": "success",
        "data": result,
    }


@router.get("/{job_id}/snapshot")
@handle_exceptions
async def get_application_snapshot(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get read-only snapshot of a submitted application."""
    snapshot = await job_tracking_manager.get_application_snapshot(
        user_id=current_user.user_id,
        job_id=job_id,
    )

    return {
        "status": "success",
        "data": snapshot,
    }


# =============================================================================
# INTERVIEWS
# =============================================================================


@router.post("/{job_id}/interview")
@handle_exceptions
async def schedule_interview(
    job_id: str,
    request: ScheduleInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Schedule an interview for a job."""
    job = await company_manager.get_job(job_id)

    result = await interview_manager.schedule(
        user_id=current_user.user_id,
        company_id=job.company_id,
        scheduled_at=request.interview_date,
        interview_type=request.interview_type or "other",
        job_id=job_id,
    )

    return {
        "status": "success",
        "message": "Interview scheduled",
        "data": result.model_dump(),
    }


@router.delete("/{job_id}/interview")
@handle_exceptions
async def clear_interview(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Clear scheduled interview without untracking the job."""
    interviews = await interview_manager.get_by_job(
        user_id=current_user.user_id,
        job_id=job_id,
    )
    scheduled = [i for i in interviews if i.status in ("scheduled", "rescheduled")]
    for i in scheduled:
        await interview_manager.cancel(
            user_id=current_user.user_id,
            interview_id=i.id,
        )

    return {
        "status": "success",
        "message": "Interview cleared",
    }


@router.post("/{job_id}/interview/complete")
@handle_exceptions
async def complete_interview(
    job_id: str,
    request: CompleteInterviewRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Record interview outcome."""
    interviews = await interview_manager.get_by_job(
        user_id=current_user.user_id,
        job_id=job_id,
    )
    scheduled = [i for i in interviews if i.status in ("scheduled", "rescheduled")]
    if not scheduled:
        raise ValidationException("No active interview found for this job")

    await interview_manager.complete(
        user_id=current_user.user_id,
        interview_id=scheduled[0].id,
        outcome=request.outcome,
        notes=request.notes,
    )

    return {
        "status": "success",
        "message": "Interview completed",
    }


# =============================================================================
# OFFERS
# =============================================================================


@router.post("/{job_id}/offer")
@handle_exceptions
async def record_offer(
    job_id: str,
    request: RecordOfferRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Record an offer for a job."""
    tracking = await job_tracking_manager.record_offer(
        user_id=current_user.user_id,
        job_id=job_id,
        salary=request.salary,
        equity=request.equity,
        bonus=request.bonus,
        deadline=request.deadline,
    )

    return {
        "status": "success",
        "message": "Offer recorded",
        "data": tracking,
    }


@router.post("/{job_id}/offer/accept")
@handle_exceptions
async def accept_offer(
    job_id: str,
    request: AcceptOfferRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Accept an offer."""
    await job_tracking_manager.accept_offer(
        user_id=current_user.user_id,
        job_id=job_id,
        start_date=request.start_date,
    )

    return {
        "status": "success",
        "message": "Offer accepted",
    }


@router.post("/{job_id}/offer/decline")
@handle_exceptions
async def decline_offer(
    job_id: str,
    request: DeclineOfferRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Decline an offer."""
    tracking = await job_tracking_manager.decline_offer(
        user_id=current_user.user_id,
        job_id=job_id,
        reason=request.reason,
    )

    return {
        "status": "success",
        "message": "Offer declined",
        "data": tracking,
    }


# =============================================================================
# TIMELINE & ACTIVITIES
# =============================================================================


@router.get("/{job_id}/timeline")
@handle_exceptions
async def get_timeline(
    job_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get activity timeline for a job."""
    timeline = await job_tracking_manager.get_timeline(
        user_id=current_user.user_id,
        job_id=job_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": timeline,
    }


@router.post("/{job_id}/activity")
@handle_exceptions
async def add_activity(
    job_id: str,
    request: AddActivityRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Add a custom activity to job timeline."""
    activity = await job_tracking_manager.log_activity(
        user_id=current_user.user_id,
        job_id=job_id,
        activity_type=request.activity_type,
        title=request.title,
        notes=request.notes,
        contact_id=request.contact_id,
        metadata=request.metadata,
    )

    return {
        "status": "success",
        "message": "Activity added",
        "data": activity,
    }
