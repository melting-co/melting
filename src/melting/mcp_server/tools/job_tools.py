"""
MCP Tools for Job Operations

Tools for tracking, managing, and discovering jobs.
"""

from typing import Annotated, List, Literal, Optional, Union

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.connectors.scraper_client import scraper_client
from melting.core.company_manager import company_manager
from melting.core.job_tracking_manager import job_tracking_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.job_responses import (
    CompanyJobsResult,
    DiscoveryStatusResult,
    JobDetail,
    JobDetailsUpdateResult,
    JobErrorResult,
    JobListResult,
    JobPostingContent,
    JobSummary,
    JobTrackingResult,
    SaveExtractedJobsResult,
    UntrackResult,
)

# Type aliases for common Literal types
JobStatus = Literal["saved", "applied", "interviewing", "offer", "rejected", "withdrawn"]
JobAction = Literal["track", "update", "untrack"]


@mcp.tool
async def get_tracked_jobs(
    company_id: Annotated[Optional[str], Field(description="Filter by company UUID")] = None,
    status: Annotated[Optional[JobStatus], Field(description="Filter by application status")] = None,
    limit: Annotated[int, Field(description="Max jobs to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
) -> JobListResult:
    """List your tracked jobs with optional filters."""
    jobs = await job_tracking_manager.get_tracked_jobs(
        user_id=user_id,
        company_id=company_id,
        status=status,
        limit=limit,
    )
    summaries = [JobSummary.from_tracked_dict(j) for j in jobs]
    return JobListResult(jobs=summaries, count=len(jobs))


@mcp.tool
async def get_job(
    job_id: Annotated[str, Field(description="UUID of the job")],
    user_id: str = Depends(get_current_user_id),
) -> Union[JobDetail, JobErrorResult]:
    """Get detailed information about a tracked job including status, company info, and activity timeline."""
    job = await job_tracking_manager.get_tracked_job(user_id, job_id)

    if not job:
        return JobErrorResult(error="Job not found or not tracked")

    return JobDetail.from_full_tracked_job(job)


@mcp.tool
async def update_job(
    job_id: Annotated[str, Field(description="UUID of the job")],
    action: Annotated[JobAction, Field(description="Operation to perform")],
    status: Annotated[Optional[JobStatus], Field(description="New status (for update action)")] = None,
    notes: Annotated[Optional[str], Field(description="Notes about this job")] = None,
    user_id: str = Depends(get_current_user_id),
) -> Union[JobTrackingResult, UntrackResult, JobErrorResult]:
    """
    Track, update, or untrack a job.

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
    """
    if action == "track":
        tracking = await job_tracking_manager.track_job(
            user_id=user_id,
            job_id=job_id,
            notes=notes,
        )
        return JobTrackingResult.from_tracking_response(
            tracking, message="Job now tracked"
        )

    elif action == "update":
        if status:
            tracking = await job_tracking_manager.update_status(
                user_id=user_id,
                job_id=job_id,
                status=status,
            )
            return JobTrackingResult.from_tracking_response(
                tracking, message=f"Status updated to {status}"
            )
        else:
            # Update notes only
            tracking = await job_tracking_manager.update_notes(
                user_id=user_id,
                job_id=job_id,
                notes=notes,
            )
            return JobTrackingResult.from_tracking_response(
                tracking, message="Notes updated"
            )

    elif action == "untrack":
        removed = await job_tracking_manager.untrack_job(user_id, job_id)
        return UntrackResult(
            success=removed,
            message="Job untracked" if removed else "Job was not tracked",
        )

    else:
        return JobErrorResult(
            error=f"Invalid action: {action}. Must be one of: track, update, untrack"
        )


@mcp.tool
async def get_company_jobs(
    company_id: Annotated[str, Field(description="UUID of the company")],
    department: Annotated[Optional[str], Field(description="Filter by department name")] = None,
    active_only: Annotated[bool, Field(description="Only return active listings")] = True,
    limit: Annotated[int, Field(description="Max jobs to return", ge=1, le=500)] = 100,
) -> CompanyJobsResult:
    """
    Get all discovered jobs at a company.

    Returns jobs from the company's career page that have been discovered via scraping.
    These are the available positions you can track.

    IMPORTANT - Check the last_discovered_at field in the response:
    - If no jobs exist (count=0), call discover_jobs to find them
    - If last_discovered_at is over 24 hours ago, call discover_jobs to refresh
    - If jobs exist and are fresh, do NOT call discover_jobs

    AFTER CALLING discover_jobs:
    Discovery is async. Wait at least 30 seconds before checking results.
    If no jobs appear, they may still be processing - large companies with
    custom career pages can take up to 10-20 minutes. Check back later rather
    than polling repeatedly.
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
    summaries = [JobSummary.from_job(j, company_name) for j in jobs]

    # Find most recent discovery time
    last_discovered_at = None
    if jobs:
        discovered_times = [j.discovered_at for j in jobs if j.discovered_at]
        if discovered_times:
            last_discovered_at = max(discovered_times).isoformat()

    return CompanyJobsResult(
        jobs=summaries,
        count=len(jobs),
        last_discovered_at=last_discovered_at,
    )


@mcp.tool
async def discover_jobs(
    company_id: Annotated[str, Field(description="UUID of the company")],
) -> DiscoveryStatusResult:
    """
    Trigger job discovery for a company.

    PREREQUISITE: The company MUST have a career_page_url set. If not, this tool
    will return an error. Use WebSearch to find the career page URL first, then
    call update_company to save it before calling this tool.

    IMPORTANT - Only call this tool when:
    1. get_company_jobs returned count=0 (no jobs exist), OR
    2. get_company_jobs.last_discovered_at is over 24 hours ago

    Do NOT call if jobs exist and were discovered recently - this wastes
    scraping resources and slows down the user experience.

    Initiates scraping of the company's career page to find job listings.
    This is an ASYNC operation - jobs will appear once scraping completes.

    The scraper automatically handles:
    - ATS job boards (Ashby, Greenhouse, Lever, Dover, YC) via direct API
    - Custom career pages via browser rendering + LLM extraction
    - Pagination (up to 20 pages)

    TIMING EXPECTATIONS:
    - ATS companies (Greenhouse, Lever, etc.): ~5-10 seconds
    - Custom career pages: 30 seconds to 2 minutes
    - Large companies (100+ jobs, pagination): up to 10-20 minutes

    Wait at least 30 seconds before checking results with get_company_jobs.
    If no jobs appear after 30 seconds, they are likely still being processed.
    For large companies, check back after a few minutes rather than polling.

    DO NOT attempt manual job extraction via WebSearch, WebFetch, or browser
    automation. The scraper handles all discovery paths automatically.
    """
    # Validate company has career_page_url before triggering discovery
    company = await company_manager.get(company_id)
    if not company:
        return DiscoveryStatusResult(
            status="error",
            company_id=company_id,
            message=f"Company not found: {company_id}",
        )

    if not company.career_page_url:
        return DiscoveryStatusResult(
            status="error",
            company_id=company_id,
            message=(
                f"No career page URL set for {company.name}. "
                f"Use WebSearch to find their careers page (e.g., \"{company.name} careers\"), "
                f"then call update_company(company_id, career_page_url=...) before discovering jobs."
            ),
        )

    status = await company_manager.trigger_job_discovery(company_id)
    return DiscoveryStatusResult(
        status=status.status,
        company_id=status.company_id,
        job_id=status.job_id,
        message=status.message,
        contacts_found=status.contacts_found,
    )


@mcp.tool
async def update_job_details(
    job_id: Annotated[str, Field(description="UUID of the job to update")],
    description: Annotated[str, Field(description="Full job description text")],
    requirements: Annotated[Optional[list], Field(description="List of requirements")] = None,
    salary_min: Annotated[Optional[int], Field(description="Minimum salary (e.g., 150000)", ge=0)] = None,
    salary_max: Annotated[Optional[int], Field(description="Maximum salary (e.g., 200000)", ge=0)] = None,
    salary_currency: Annotated[str, Field(description="Currency code")] = "USD",
    experience_years_min: Annotated[Optional[int], Field(description="Min years experience required", ge=0)] = None,
    experience_years_max: Annotated[Optional[int], Field(description="Max years experience", ge=0)] = None,
    employment_type: Annotated[Optional[str], Field(description="Full-time, Part-time, Contract, etc.")] = None,
    department: Annotated[Optional[str], Field(description="Department or team name")] = None,
    remote_policy: Annotated[Optional[str], Field(description="Remote, Hybrid, On-site")] = None,
    skills: Annotated[Optional[list], Field(description="Technical or soft skills required")] = None,
    benefits: Annotated[Optional[list], Field(description="Benefits mentioned")] = None,
    equity: Annotated[Optional[bool], Field(description="Equity compensation offered")] = None,
    visa_sponsorship: Annotated[Optional[bool], Field(description="Visa sponsorship available")] = None,
    education: Annotated[Optional[str], Field(description="Required education level")] = None,
    reports_to: Annotated[Optional[str], Field(description="Who this role reports to")] = None,
    team_size: Annotated[Optional[str], Field(description="Size of the team")] = None,
    seniority: Annotated[Optional[str], Field(description="Level: junior, mid, senior, staff, principal, manager, director")] = None,
) -> JobDetailsUpdateResult:
    """
    Save extracted job details to the database.

    Use this after browsing a job posting URL and extracting the details.
    This enriches the job with full description, requirements, salary, etc.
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
    if seniority:
        additional_data["seniority"] = seniority

    if additional_data:
        enrichment["additional_data"] = additional_data

    # Update job in database
    await companies_dao.update_job(job_id, {
        "enrichment": enrichment,
        "enrichment_status": "complete",
        "enrichment_error": None,
        "enriched_at": datetime.now(timezone.utc),
    })

    return JobDetailsUpdateResult(
        success=True,
        job_id=job_id,
        enrichment_status="complete",
        fields_saved=list(enrichment.keys()),
    )


@mcp.tool
async def fetch_job_posting(
    url: Annotated[str, Field(description="Full URL of the job posting")],
) -> JobPostingContent:
    """
    Fetch a job posting and return its content for extraction.

    WORKFLOW: This tool returns raw content. You MUST then:
    1. Extract structured data (description, requirements, salary, etc.) from the content
    2. Call `update_job_details` to save the extracted data to the database

    Automatically detects the job board type from the URL:
    - Ashby, Greenhouse, Lever, Dover, YC -> HTTP API (fast, no browser needed)
    - Custom career pages -> Browser rendering (handles JavaScript)
    """
    result = await scraper_client.fetch_job_content(url=url)

    return JobPostingContent(
        content=result["content"],
        content_type=result["content_type"],
        source=result["source"],
        title=result.get("title"),
        location=result.get("location"),
    )


@mcp.tool
async def save_extracted_jobs(
    company_id: Annotated[str, Field(description="UUID of the company")],
    jobs: Annotated[List[dict], Field(description="List of job objects extracted from careers page")],
    career_page_url: Annotated[Optional[str], Field(description="URL of the careers page where jobs were found")] = None,
) -> Union[SaveExtractedJobsResult, JobErrorResult]:
    """
    DEPRECATED — DO NOT USE. The scraper handles all job extraction automatically.

    This tool exists for rare admin edge cases only. For normal job discovery:
    1. Find career page URLs via WebSearch
    2. Save them with update_company(career_page_url=..., alternative_sources=[...])
    3. Call discover_jobs(company_id) — the scraper extracts and saves jobs via webhook

    The scraper handles ATS APIs, JavaScript rendering, pagination, and LLM extraction.
    Manual extraction is not needed and produces lower quality results.
    """
    result = await company_manager.save_manually_extracted_jobs(
        company_id=company_id,
        jobs=jobs,
        career_page_url=career_page_url,
    )

    return SaveExtractedJobsResult(
        success=True,
        jobs_saved=result["jobs_saved"],
        company_id=result["company_id"],
        company_name=result["company_name"],
        message=f"Successfully saved {result['jobs_saved']} jobs for {result['company_name']}",
    )
