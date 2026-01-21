"""
MCP Tools for Job Operations

Tools for tracking, managing, and discovering jobs.
"""

from typing import Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.company_manager import company_manager
from melting.core.job_tracking_manager import job_tracking_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.job_responses import (
    JobDetail,
    JobSummary,
    JobTrackingResult,
)


@mcp.tool
async def get_tracked_jobs(
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    List your tracked jobs.

    Args:
        company_id: Filter by company UUID (optional)
        status: Filter by status: saved, applied, interviewing, offer, rejected, withdrawn
        limit: Max number to return (default 50)

    Returns:
        List of tracked jobs with job details and tracking info
    """
    user_id = get_user_id(ctx)
    jobs = await job_tracking_manager.get_tracked_jobs(
        user_id=user_id,
        company_id=company_id,
        status=status,
        limit=limit,
    )
    summaries = [JobSummary.from_tracked_dict(j).model_dump() for j in jobs]
    return {"jobs": summaries, "count": len(jobs)}


@mcp.tool
async def get_job(
    job_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get detailed information about a tracked job.

    Includes job details, tracking status, company info, and activity timeline.

    Args:
        job_id: UUID of the job

    Returns:
        Full job details with tracking info, company, and activities.
        Returns error if job not found or not tracked.
    """
    user_id = get_user_id(ctx)
    job = await job_tracking_manager.get_tracked_job(user_id, job_id)

    if not job:
        return {"error": "Job not found or not tracked"}

    return JobDetail.from_full_tracked_job(job).model_dump()


@mcp.tool
async def track_job(
    job_id: str,
    notes: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Add a job to your tracked pipeline.

    Jobs start with status "saved". Use update_job_status to progress through the pipeline.

    Args:
        job_id: UUID of the job to track
        notes: Optional notes about this job

    Returns:
        Tracking record with status and timestamps
    """
    user_id = get_user_id(ctx)
    tracking = await job_tracking_manager.track_job(
        user_id=user_id,
        job_id=job_id,
        notes=notes,
    )
    return JobTrackingResult.from_tracking_response(
        tracking, message="Job now tracked"
    ).model_dump()


@mcp.tool
async def update_job_status(
    job_id: str,
    status: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Update the status of a tracked job.

    Valid statuses (in typical order):
    - saved: Initial state when job is tracked
    - applied: You've submitted an application
    - interviewing: You're in the interview process
    - offer: You've received an offer
    - rejected: Application was rejected
    - withdrawn: You withdrew from consideration

    Args:
        job_id: UUID of the tracked job
        status: New status (saved/applied/interviewing/offer/rejected/withdrawn)

    Returns:
        Updated tracking record
    """
    user_id = get_user_id(ctx)
    tracking = await job_tracking_manager.update_status(
        user_id=user_id,
        job_id=job_id,
        status=status,
    )
    return JobTrackingResult.from_tracking_response(
        tracking, message=f"Status updated to {status}"
    ).model_dump()


@mcp.tool
async def untrack_job(
    job_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Remove a job from your tracked pipeline.

    Args:
        job_id: UUID of the job to untrack

    Returns:
        Success status
    """
    user_id = get_user_id(ctx)
    removed = await job_tracking_manager.untrack_job(user_id, job_id)
    return {
        "success": removed,
        "message": "Job untracked" if removed else "Job was not tracked",
    }


@mcp.tool
async def get_company_jobs(
    company_id: str,
    department: Optional[str] = None,
    active_only: bool = True,
    limit: int = 100,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get all discovered jobs at a company.

    Returns jobs from the company's career page that have been discovered via scraping.
    These are the available positions you can track.

    Args:
        company_id: UUID of the company
        department: Filter by department name (optional)
        active_only: If True, only return active job listings (default True)
        limit: Max number to return (default 100)

    Returns:
        List of jobs with title, location, department, salary, etc.
    """
    # Get company name for the response
    company = await company_manager.get_company(company_id)
    company_name = company.name if company else "Unknown Company"

    jobs = await company_manager.get_jobs(
        company_id=company_id,
        department=department,
        active_only=active_only,
        limit=limit,
    )
    summaries = [JobSummary.from_job(j, company_name).model_dump() for j in jobs]
    return {"jobs": summaries, "count": len(jobs)}


@mcp.tool
async def discover_jobs(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Trigger job discovery for a company.

    Initiates scraping of the company's career page to find job listings.
    This is an async operation - jobs will appear once scraping completes.

    Args:
        company_id: UUID of the company to discover jobs for

    Returns:
        Operation status (queued/pending/processing/complete/failed)
    """
    status = await company_manager.trigger_job_discovery(company_id)
    return status.model_dump()
