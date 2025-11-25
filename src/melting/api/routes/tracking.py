"""API routes for company-level tracking and pipeline management"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.response_handler import handle_exceptions
from melting.core.tracking_manager import tracking_manager

router = APIRouter(prefix="/api/tracking", tags=["tracking"])


# ============================================
# REQUEST MODELS
# ============================================

class UpdateStatusRequest(BaseModel):
    status: str


class UpdatePriorityRequest(BaseModel):
    priority: str


class UpdateInterestedJobsRequest(BaseModel):
    job_ids: List[str]


# ============================================
# PIPELINE ENDPOINTS
# ============================================

@handle_exceptions()
@router.get("/companies")
async def get_pipeline_companies(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get companies in user's pipeline.

    Query params:
    - status: Filter by pipeline stage (researching, outreach_started, in_conversation, interviewing, offer, rejected, paused)
    - priority: Filter by priority (low, medium, high)
    - limit, offset: Pagination
    """
    result = await tracking_manager.get_pipeline_companies(
        user_id=current_user.user_id,
        status=status,
        priority=priority,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.get("/companies/{company_id}")
async def get_company_details(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get full tracking details for a company including contacts and interested jobs."""
    result = await tracking_manager.get_company_details(
        user_id=current_user.user_id,
        company_id=company_id
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.put("/companies/{company_id}/status")
async def update_company_status(
    company_id: str,
    request: UpdateStatusRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update company pipeline status.

    Valid statuses: researching, outreach_started, in_conversation, interviewing, offer, rejected, paused

    Status transitions are validated - not all transitions are allowed.
    """
    result = await tracking_manager.update_company_status(
        user_id=current_user.user_id,
        company_id=company_id,
        new_status=request.status
    )

    return {
        "status": "success",
        "message": f"Company status updated to {request.status}",
        "data": result
    }


@handle_exceptions()
@router.put("/companies/{company_id}/priority")
async def update_company_priority(
    company_id: str,
    request: UpdatePriorityRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update company priority.

    Valid priorities: low, medium, high
    """
    result = await tracking_manager.update_company_priority(
        user_id=current_user.user_id,
        company_id=company_id,
        priority=request.priority
    )

    return {
        "status": "success",
        "message": f"Company priority updated to {request.priority}",
        "data": result
    }


@handle_exceptions()
@router.put("/companies/{company_id}/jobs")
async def update_interested_jobs(
    company_id: str,
    request: UpdateInterestedJobsRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update interested jobs for a company.

    Job IDs must exist and belong to the specified company.
    """
    result = await tracking_manager.update_interested_jobs(
        user_id=current_user.user_id,
        company_id=company_id,
        job_ids=request.job_ids
    )

    return {
        "status": "success",
        "message": f"Updated interested jobs ({len(request.job_ids)} jobs)",
        "data": result
    }


# ============================================
# ANALYTICS ENDPOINTS
# ============================================

@handle_exceptions()
@router.get("/stats")
async def get_pipeline_stats(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get pipeline analytics.

    Returns:
    - pipeline_summary: Count of companies by status
    - total_companies: Total companies in pipeline
    - response_rate: Percentage of outreach that got responses
    - by_priority: Count of companies by priority
    """
    result = await tracking_manager.get_pipeline_stats(
        user_id=current_user.user_id
    )

    return {
        "status": "success",
        "data": result
    }
