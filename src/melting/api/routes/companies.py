"""API routes for companies"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.companies.company_manager import get_company_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/companies", tags=["companies"])


class SelectApolloCompanyRequest(BaseModel):
    apollo_id: str
    domain: str


class TrackCompanyRequest(BaseModel):
    status: Optional[str] = "researching"
    notes: Optional[str] = None


class UpdateCompanyTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


@handle_exceptions()
@router.get("/{company_id}")
async def get_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get company by ID with jobs and contacts (includes user tracking status)"""
    from melting.core.contacts.contact_manager import contact_manager
    from melting.core.jobs.job_manager import job_manager
    from melting.core.messages.message_manager import message_manager

    company_manager = get_company_manager()
    company = await company_manager.get_company(company_id)

    # Fetch jobs with tracking status
    jobs_list = await job_manager.get_active_jobs_by_company_with_tracking(
        company_id,
        current_user.user_id
    )
    jobs = [
        {
            "id": job["id"],
            "title": job["title"],
            "location": job.get("location"),
            "employment_type": job.get("employment_type"),
            "seniority_level": job.get("seniority_level"),
            "salary_min": job.get("salary_min"),
            "salary_max": job.get("salary_max"),
            "url": job.get("application_url"),
            "posted_at": job["posted_date"].isoformat() if job.get("posted_date") else None,
            "is_tracked": job["is_tracked"],
            "tracking_status": job.get("tracking_status"),
        }
        for job in jobs_list
    ]

    # Fetch contacts with tracking status
    contacts_list = await contact_manager.get_company_contacts_with_tracking(
        company_id,
        current_user.user_id
    )
    contacts = [
        {
            "id": c.get("id"),
            "name": f"{c['first_name']} {c['last_name']}".strip(),  # DB NOT NULL
            "first_name": c.get("first_name"),
            "last_name": c.get("last_name"),
            "title": c.get("title"),
            "email": c.get("email"),
            "phone": c.get("phone"),
            "linkedin_url": c.get("linkedin_url"),
            "location": c.get("location"),
            "enriched_at": c.get("enriched_at"),
            "is_tracked": c["is_tracked"],
            "tracking_status": c.get("tracking_status"),
        }
        for c in contacts_list
    ]

    # Get messages count (lightweight query, not full messages)
    messages_count = await message_manager.count_messages_for_company(
        user_id=current_user.user_id,
        company_id=company_id
    )

    return {
        "status": "success",
        "data": {
            **company,
            "jobs": jobs,
            "contacts": contacts,
            "messages_count": messages_count,
        }
    }


@handle_exceptions()
@router.post("/search")
async def search_companies(
    query: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100)
) -> Dict[str, Any]:
    """
    Search companies by name with Apollo fallback.

    1. Searches local DB first
    2. If no results, searches Apollo API
    3. Returns results with 'source' field ('local' or 'apollo')
    """
    company_manager = get_company_manager()
    companies = await company_manager.search_companies(query, limit=limit)

    return {
        "status": "success",
        "data": companies
    }


@handle_exceptions()
@router.post("/apollo/select")
async def select_apollo_company(
    request: SelectApolloCompanyRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Select an Apollo search result, enrich it, and save to local DB.

    Args:
        apollo_id: Apollo organization ID from search results
        domain: Company domain (e.g., 'stripe.com')

    Returns:
        Enriched company saved to local DB
    """
    company_manager = get_company_manager()
    company = await company_manager.select_apollo_company(
        apollo_id=request.apollo_id,
        domain=request.domain
    )

    return {
        "status": "success",
        "data": company
    }


@handle_exceptions()
@router.get("/tracked/list")
async def get_tracked_companies(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all companies user is tracking"""
    from melting.core.companies.company_pipeline_manager import company_pipeline_manager

    companies = await company_pipeline_manager.get_tracked_companies(
        user_id=current_user.user_id,
        status=status
    )

    # Add source field for frontend compatibility
    for company in companies:
        company["source"] = "local"

    return {
        "status": "success",
        "data": companies
    }


# ============================================
# COMPANY TRACKING ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("/{company_id}/track")
async def track_company(
    company_id: str,
    request: TrackCompanyRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a company for the current user"""
    from melting.core.companies.company_pipeline_manager import company_pipeline_manager

    tracking = await company_pipeline_manager.track_company(
        user_id=current_user.user_id,
        company_id=company_id,
        status=request.status,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Company tracked successfully",
        "data": tracking
    }


@handle_exceptions()
@router.delete("/{company_id}/track")
async def untrack_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a company"""
    from melting.core.companies.company_pipeline_manager import company_pipeline_manager

    await company_pipeline_manager.untrack_company(
        user_id=current_user.user_id,
        company_id=company_id
    )

    return {
        "status": "success",
        "message": "Company untracked successfully"
    }


@handle_exceptions()
@router.put("/{company_id}/track")
async def update_company_tracking(
    company_id: str,
    request: UpdateCompanyTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update company tracking status or notes"""
    from melting.core.companies.company_pipeline_manager import company_pipeline_manager

    updated = await company_pipeline_manager.update_tracking(
        user_id=current_user.user_id,
        company_id=company_id,
        status=request.status,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Company tracking updated successfully",
        "data": updated
    }


@handle_exceptions()
@router.post("/{company_id}/find-jobs")
async def find_jobs_for_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Find jobs for a company (auto-discovers job boards and scrapes them).

    This is the "smart" endpoint that:
    1. Checks if jobs already exist in the database
    2. If not, discovers job board URLs using AI
    3. Scrapes the discovered job boards
    4. Returns all jobs

    Args:
        company_id: Company ID

    Returns:
        {"status": "success", "data": {"jobs": [...]}}
    """
    from melting.core.jobs.job_manager import job_manager

    result = await job_manager.find_jobs_for_company(company_id)

    # result is a dict with keys: jobs, count, source, message, scrape_info (optional)
    jobs_list = result["jobs"]

    return {
        "status": "success",
        "message": result.get("message", f"Found {len(jobs_list)} jobs"),  # noqa: ignore principle linter - fallback message
        "data": {
            "jobs": jobs_list,
            "count": result["count"],
            "source": result.get("source"),
        }
    }


@handle_exceptions()
@router.post("/{company_id}/find-contacts")
async def find_contacts_for_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Find contacts for a company via Apollo.

    This is the "smart" endpoint that:
    1. Checks if contacts already exist in the database
    2. If not, searches Apollo for people at the company
    3. Creates contacts in the database
    4. Returns all contacts

    Args:
        company_id: Company ID

    Returns:
        {"status": "success", "data": {"contacts": [...]}}
    """
    from melting.core.contacts.contact_manager import contact_manager

    result = await contact_manager.find_contacts_for_company(company_id)

    # result is a dict with keys: contacts, count, source, message
    contacts_list = result["contacts"]

    return {
        "status": "success",
        "message": result.get("message", f"Found {len(contacts_list)} contacts"),  # noqa: ignore principle linter - fallback message
        "data": {
            "contacts": contacts_list,
            "count": result["count"],
            "source": result.get("source"),
        }
    }
