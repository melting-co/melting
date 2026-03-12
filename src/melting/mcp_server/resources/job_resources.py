"""
MCP Resources for Job Data

Read-only resources for job information and pipeline.
"""

import json

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.job_tracking_manager import job_tracking_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.job_responses import JobDetail, JobSummary


@mcp.resource("jobs://tracked")
async def get_tracked_jobs_resource(
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    User's tracked jobs list.

    Returns all jobs the user is tracking with status, company info, and tracking data.
    """
    user_id = get_current_user_id()
    result = await job_tracking_manager.get_tracked_jobs(
        user_id=user_id,
        limit=100,
    )
    summaries = [JobSummary.from_tracked_dict(j).model_dump() for j in result.jobs]

    return json.dumps({"jobs": summaries, "count": result.total_count})


@mcp.resource("job://{job_id}")
async def get_job_resource(
    job_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> str:
    """
    Detailed job information.

    Includes job details, tracking status, company info, and requirements.
    Returns error in response if job not found or not tracked.
    """
    user_id = get_current_user_id()
    job = await job_tracking_manager.get_tracked_job(user_id, job_id)

    if not job:
        return json.dumps({"error": "Job not found or not tracked"})

    result = JobDetail.from_full_tracked_job(job)

    return json.dumps(result.model_dump())
