"""
MCP Tools for Job Operations

Tools for tracking, managing, and discovering jobs.
"""

from typing import Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.connectors.scraper_client import scraper_client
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
async def update_job(
    job_id: str,
    action: str,
    status: Optional[str] = None,
    notes: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Track, update, or untrack a job. Use the action parameter to specify the operation.

    Actions:
    - track: Add job to your pipeline (starts with status "saved")
    - update: Update status or notes for a tracked job
    - untrack: Remove job from your pipeline

    Valid statuses (for update action):
    - saved: Initial state when job is tracked
    - applied: You've submitted an application
    - interviewing: You're in the interview process
    - offer: You've received an offer
    - rejected: Application was rejected
    - withdrawn: You withdrew from consideration

    Args:
        job_id: UUID of the job
        action: One of: track, update, untrack
        status: New status (for update action)
        notes: Notes about this job (for track or update action)

    Returns:
        Updated tracking record or success status
    """
    user_id = get_user_id(ctx)

    if action == "track":
        tracking = await job_tracking_manager.track_job(
            user_id=user_id,
            job_id=job_id,
            notes=notes,
        )
        return JobTrackingResult.from_tracking_response(
            tracking, message="Job now tracked"
        ).model_dump()

    elif action == "update":
        if status:
            tracking = await job_tracking_manager.update_status(
                user_id=user_id,
                job_id=job_id,
                status=status,
            )
            return JobTrackingResult.from_tracking_response(
                tracking, message=f"Status updated to {status}"
            ).model_dump()
        else:
            # Update notes only - need to add this capability or just update status
            tracking = await job_tracking_manager.update_notes(
                user_id=user_id,
                job_id=job_id,
                notes=notes,
            )
            return JobTrackingResult.from_tracking_response(
                tracking, message="Notes updated"
            ).model_dump()

    elif action == "untrack":
        removed = await job_tracking_manager.untrack_job(user_id, job_id)
        return {
            "success": removed,
            "message": "Job untracked" if removed else "Job was not tracked",
        }

    else:
        return {
            "success": False,
            "error": f"Invalid action: {action}. Must be one of: track, update, untrack",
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

    IMPORTANT - Check the last_discovered_at field in the response:
    - If no jobs exist (count=0), call discover_jobs to find them
    - If last_discovered_at is over 24 hours ago, call discover_jobs to refresh
    - If jobs exist and are fresh, do NOT call discover_jobs

    Args:
        company_id: UUID of the company
        department: Filter by department name (optional)
        active_only: If True, only return active job listings (default True)
        limit: Max number to return (default 100)

    Returns:
        jobs: List of jobs with title, location, department, salary, etc.
        count: Number of jobs
        last_discovered_at: When jobs were last discovered (use to check freshness)
    """
    # Get company name for the response
    company = await company_manager.get(company_id)
    company_name = company.name if company else "Unknown Company"

    jobs = await company_manager.get_jobs(
        company_id=company_id,
        department=department,
        active_only=active_only,
        limit=limit,
    )
    summaries = [JobSummary.from_job(j, company_name).model_dump() for j in jobs]

    # Find most recent discovery time
    last_discovered_at = None
    if jobs:
        discovered_times = [j.discovered_at for j in jobs if j.discovered_at]
        if discovered_times:
            last_discovered_at = max(discovered_times).isoformat()

    return {
        "jobs": summaries,
        "count": len(jobs),
        "last_discovered_at": last_discovered_at,
    }


@mcp.tool
async def discover_jobs(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Trigger job discovery for a company.

    IMPORTANT - Only call this tool when:
    1. get_company_jobs returned count=0 (no jobs exist), OR
    2. get_company_jobs.last_discovered_at is over 24 hours ago

    Do NOT call if jobs exist and were discovered recently - this wastes
    scraping resources and slows down the user experience.

    Initiates scraping of the company's career page to find job listings.
    This is an async operation - jobs will appear once scraping completes.

    Args:
        company_id: UUID of the company to discover jobs for

    Returns:
        Operation status (queued/pending/processing/complete/failed)
    """
    status = await company_manager.trigger_job_discovery(company_id)
    return status.model_dump()


@mcp.tool
async def update_job_details(
    job_id: str,
    description: str,
    requirements: Optional[list] = None,
    salary_min: Optional[int] = None,
    salary_max: Optional[int] = None,
    salary_currency: str = "USD",
    experience_years_min: Optional[int] = None,
    experience_years_max: Optional[int] = None,
    employment_type: Optional[str] = None,
    department: Optional[str] = None,
    remote_policy: Optional[str] = None,
    skills: Optional[list] = None,
    benefits: Optional[list] = None,
    equity: Optional[bool] = None,
    visa_sponsorship: Optional[bool] = None,
    education: Optional[str] = None,
    reports_to: Optional[str] = None,
    team_size: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Save extracted job details to the database.

    Use this after browsing a job posting URL and extracting the details.
    This enriches the job with full description, requirements, salary, etc.

    Args:
        job_id: UUID of the job to update
        description: Full job description text
        requirements: List of requirements (skills, qualifications, experience)
        salary_min: Minimum salary (numeric, e.g., 150000)
        salary_max: Maximum salary (numeric, e.g., 200000)
        salary_currency: Currency code (default: USD)
        experience_years_min: Minimum years of experience required
        experience_years_max: Maximum years of experience
        employment_type: Full-time, Part-time, Contract, etc.
        department: Department or team name
        remote_policy: Remote, Hybrid, On-site, or specific details
        skills: List of specific technical or soft skills
        benefits: List of benefits mentioned
        equity: Whether equity compensation is offered
        visa_sponsorship: Whether visa sponsorship is available
        education: Required education level or degrees
        reports_to: Who this role reports to
        team_size: Size of the team

    Returns:
        Updated job details with enrichment status
    """
    from datetime import datetime, timezone

    from melting.core.dao.companies_dao import companies_dao

    # Build enrichment object
    enrichment = {
        "description": description,
        "requirements": requirements or [],
    }

    # Add salary if provided
    if salary_min or salary_max:
        enrichment["salary"] = {
            "min": salary_min,
            "max": salary_max,
            "currency": salary_currency,
        }

    # Add experience years if provided
    if experience_years_min or experience_years_max:
        enrichment["experience_years"] = {
            "min": experience_years_min,
            "max": experience_years_max,
        }

    # Add additional data
    additional_data = {}
    if employment_type:
        additional_data["employment_type"] = employment_type
    if department:
        additional_data["department"] = department
    if remote_policy:
        additional_data["remote_policy"] = remote_policy
    if skills:
        additional_data["skills"] = skills
    if benefits:
        additional_data["benefits"] = benefits
    if equity is not None:
        additional_data["equity"] = equity
    if visa_sponsorship is not None:
        additional_data["visa_sponsorship"] = visa_sponsorship
    if education:
        additional_data["education"] = education
    if reports_to:
        additional_data["reports_to"] = reports_to
    if team_size:
        additional_data["team_size"] = team_size

    if additional_data:
        enrichment["additional_data"] = additional_data

    # Update job in database
    await companies_dao.update_job(job_id, {
        "enrichment": enrichment,
        "enrichment_status": "complete",
        "enrichment_error": None,
        "enriched_at": datetime.now(timezone.utc),
    })

    return {
        "success": True,
        "job_id": job_id,
        "enrichment_status": "complete",
        "fields_saved": list(enrichment.keys()),
    }


@mcp.tool
async def fetch_job_posting(
    url: str,
) -> dict:
    """
    Fetch a job posting and return its content for extraction.

    WORKFLOW: This tool returns raw content. You MUST then:
    1. Extract structured data (description, requirements, salary, etc.) from the content
    2. Call `update_job_details` to save the extracted data to the database

    Automatically detects the job board type from the URL:
    - Ashby, Greenhouse, Lever, Dover, YC -> HTTP API (fast, no browser needed)
    - Custom career pages -> Browser rendering (handles JavaScript)

    Args:
        url: Full URL of the job posting to fetch

    Returns:
        content: The job posting content (description, requirements, etc.)
        content_type: Format of the content ('html' or 'text')
        source: Which fetcher was used (ashby/greenhouse/lever/dover/yc/company_site)
        title: Job title if available
        location: Job location if available
    """
    result = await scraper_client.fetch_job_content(url=url)

    return {
        "content": result["content"],
        "content_type": result["content_type"],
        "source": result["source"],
        "title": result.get("title"),
        "location": result.get("location"),
    }
