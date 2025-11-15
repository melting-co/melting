"""API routes for jobs"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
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
