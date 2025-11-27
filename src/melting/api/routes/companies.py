"""API routes for companies"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.companies import get_company_manager
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/companies", tags=["companies"])


class CreateCompanyRequest(BaseModel):
    name: str
    website: Optional[str] = None
    domain: Optional[str] = None
    career_page_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None


class UpdateJobBoardUrlsRequest(BaseModel):
    job_board_urls: Dict[str, str]  # {"greenhouse": "https://...", "lever": "https://..."}


@handle_exceptions()
@router.get("/{company_id}")
async def get_company(company_id: str) -> Dict[str, Any]:
    """Get company by ID with jobs and contacts"""
    from melting.core.dao.jobs_dao import jobs_dao
    from melting.core.contacts.contact_manager import contact_manager

    company_manager = get_company_manager()
    company = await company_manager.get_company(company_id)

    # Fetch jobs for this company
    jobs_list = await jobs_dao.get_active_by_company(company_id)
    jobs = [
        {
            "id": job.id,
            "title": job.title,
            "location": job.location,
            "department": job.department,
            "employment_type": job.employment_type,
            "experience_level": job.experience_level,
            "salary_range": job.salary_range,
            "url": job.url,
            "posted_at": job.posted_at.isoformat() if job.posted_at else None,
            "is_active": job.is_active,
        }
        for job in jobs_list
    ]

    # Fetch contacts for this company
    contacts_list = await contact_manager.get_company_contacts(company_id)
    contacts = [
        {
            "id": c.get("id"),
            "name": f"{c.get('first_name', '')} {c.get('last_name', '')}".strip(),
            "first_name": c.get("first_name"),
            "last_name": c.get("last_name"),
            "title": c.get("title"),
            "email": c.get("email"),
            "phone": c.get("phone"),
            "linkedin_url": c.get("linkedin_url"),
            "location": c.get("location"),
            "enriched_at": c.get("enriched_at"),
        }
        for c in contacts_list
    ]

    return {
        "status": "success",
        "data": {
            **company,
            "jobs": jobs,
            "contacts": contacts,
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


class SelectApolloCompanyRequest(BaseModel):
    apollo_id: str
    domain: str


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
@router.get("")
async def list_companies(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """List all companies with pagination"""
    company_manager = get_company_manager()
    companies = await company_manager.list_companies(limit=limit, offset=offset)

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "count": len(companies),
            "limit": limit,
            "offset": offset
        }
    }


@handle_exceptions()
@router.post("")
async def create_company(request: CreateCompanyRequest) -> Dict[str, Any]:
    """Create new company"""
    company_manager = get_company_manager()
    company = await company_manager.create_company(**request.model_dump())

    return {
        "status": "success",
        "message": "Company created successfully",
        "data": company
    }


@handle_exceptions()
@router.put("/{company_id}/job-board-urls")
async def update_job_board_urls(
    company_id: str,
    request: UpdateJobBoardUrlsRequest
) -> Dict[str, Any]:
    """
    Manually set job board URLs for a company.

    Useful when OpenAI discovery fails or returns wrong URLs.

    Example:
        PUT /api/companies/{id}/job-board-urls
        {
            "job_board_urls": {
                "greenhouse": "https://job-boards.greenhouse.io/circleso",
                "lever": "https://jobs.lever.co/gensyn"
            }
        }
    """
    company_manager = get_company_manager()

    # Get company to verify it exists
    await company_manager.get_company(company_id)

    # Update URLs
    from melting.core.dao import companies_dao
    await companies_dao.update_job_board_urls(
        company_id=company_id,
        job_board_urls=request.job_board_urls
    )

    return {
        "status": "success",
        "message": "Job board URLs updated",
        "data": {
            "company_id": company_id,
            "job_board_urls": request.job_board_urls
        }
    }


@handle_exceptions()
@router.post("/{company_id}/scrape/greenhouse")
async def scrape_company_greenhouse(
    company_id: str,
    force_rescrape: bool = Query(False, description="If True, re-scrape all jobs even if unchanged")
) -> Dict[str, Any]:
    """
    Scrape Greenhouse jobs for a company (synchronous).

    This is a direct async call that blocks until scraping completes.
    Typically takes 5-30 seconds depending on job count.

    Args:
        company_id: Company ID to scrape
        force_rescrape: If True, re-scrape all jobs even if unchanged

    Returns:
        {
            "status": "success",
            "message": "Successfully scraped 45 jobs",
            "data": {
                "company_name": "CircleSo",
                "total_jobs_found": 45,
                "new_jobs": 12,
                "updated_jobs": 3,
                "unchanged_jobs": 30,
                "errors": []
            }
        }
    """
    from melting.core.scraping.scraping_manager import scraping_manager

    result = await scraping_manager.scrape_company_greenhouse_jobs(
        company_id=company_id,
        force_rescrape=force_rescrape
    )

    return {
        "status": "success",
        "message": f"Successfully scraped {result['total_jobs_found']} jobs from Greenhouse",
        "data": result
    }


@handle_exceptions()
@router.post("/{company_id}/scrape/ashby")
async def scrape_company_ashby(
    company_id: str,
    force_rescrape: bool = Query(False, description="If True, re-scrape all jobs even if unchanged")
) -> Dict[str, Any]:
    """
    Scrape Ashby jobs for a company (synchronous).

    Note: Ashby returns all jobs in a single request (no pagination).

    Args:
        company_id: Company ID to scrape
        force_rescrape: If True, re-scrape all jobs even if unchanged

    Returns:
        {
            "status": "success",
            "message": "Successfully scraped 15 jobs from Ashby",
            "data": {
                "company_name": "Example Co",
                "total_jobs_found": 15,
                "new_jobs": 5,
                "updated_jobs": 2,
                "unchanged_jobs": 8,
                "errors": []
            }
        }
    """
    from melting.core.scraping.scraping_manager import scraping_manager

    result = await scraping_manager.scrape_company_ashby_jobs(
        company_id=company_id,
        force_rescrape=force_rescrape
    )

    return {
        "status": "success",
        "message": f"Successfully scraped {result['total_jobs_found']} jobs from Ashby",
        "data": result
    }


@handle_exceptions()
@router.post("/{company_id}/scrape/lever")
async def scrape_company_lever(
    company_id: str,
    force_rescrape: bool = Query(False, description="If True, re-scrape all jobs even if unchanged")
) -> Dict[str, Any]:
    """
    Scrape Lever jobs for a company (synchronous).

    Note: Lever returns all jobs in a single request (no pagination).

    Args:
        company_id: Company ID to scrape
        force_rescrape: If True, re-scrape all jobs even if unchanged

    Returns:
        {
            "status": "success",
            "message": "Successfully scraped 8 jobs from Lever",
            "data": {
                "company_name": "Example Co",
                "total_jobs_found": 8,
                "new_jobs": 3,
                "updated_jobs": 1,
                "unchanged_jobs": 4,
                "errors": []
            }
        }
    """
    from melting.core.scraping.scraping_manager import scraping_manager

    result = await scraping_manager.scrape_company_lever_jobs(
        company_id=company_id,
        force_rescrape=force_rescrape
    )

    return {
        "status": "success",
        "message": f"Successfully scraped {result['total_jobs_found']} jobs from Lever",
        "data": result
    }


@handle_exceptions()
@router.post("/{company_id}/scrape/in-house")
async def scrape_company_in_house(
    company_id: str,
    force_rescrape: bool = Query(False, description="If True, re-scrape all jobs even if unchanged")
) -> Dict[str, Any]:
    """
    Scrape jobs from company's in-house career page using OpenAI.

    This endpoint:
    1. Finds the company's career page (tries common patterns like /careers, /jobs)
    2. Uses OpenAI to visit the URL and extract all job listings
    3. Handles pagination automatically
    4. Stores jobs in database with deduplication

    NOTE: This uses OpenAI's web search feature and may take 30-60 seconds.

    Args:
        company_id: Company ID to scrape
        force_rescrape: If True, re-scrape all jobs even if unchanged

    Returns:
        {
            "status": "success",
            "message": "Successfully scraped 23 jobs from in-house career page",
            "data": {
                "company_name": "Example Co",
                "total_jobs_found": 23,
                "new_jobs": 10,
                "updated_jobs": 5,
                "unchanged_jobs": 8,
                "errors": []
            }
        }
    """
    from melting.core.scraping.scraping_manager import scraping_manager

    result = await scraping_manager.scrape_in_house_jobs(
        company_id=company_id,
        force_rescrape=force_rescrape
    )

    return {
        "status": "success",
        "message": f"Successfully scraped {result['total_jobs_found']} jobs from in-house career page",
        "data": result
    }


# ============================================
# COMPANY TRACKING ENDPOINTS
# ============================================

class TrackCompanyRequest(BaseModel):
    status: Optional[str] = "interested"
    notes: Optional[str] = None


class UpdateCompanyTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


@handle_exceptions()
@router.post("/{company_id}/track")
async def track_company(
    company_id: str,
    request: TrackCompanyRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a company for the current user"""
    company_manager = get_company_manager()
    tracking = await company_manager.track_company(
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
    company_manager = get_company_manager()
    await company_manager.untrack_company(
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
    company_manager = get_company_manager()
    tracking = await company_manager.update_company_tracking(
        user_id=current_user.user_id,
        company_id=company_id,
        status=request.status,
        notes=request.notes
    )

    return {
        "status": "success",
        "message": "Company tracking updated successfully",
        "data": tracking
    }


@handle_exceptions()
@router.get("/tracked/list")
async def get_tracked_companies(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all companies user is tracking"""
    company_manager = get_company_manager()
    companies = await company_manager.get_tracked_companies(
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


@handle_exceptions()
@router.get("/{company_id}/tracking")
async def get_company_tracking_status(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get tracking status for a specific company"""
    from melting.core.exceptions import ResourceNotFoundException

    company_manager = get_company_manager()
    tracking = await company_manager.get_company_tracking_status(
        user_id=current_user.user_id,
        company_id=company_id
    )

    if not tracking:
        raise ResourceNotFoundException("Company is not being tracked")

    return {
        "status": "success",
        "data": tracking
    }


# ============================================
# APOLLO.IO INTEGRATION ENDPOINTS
# ============================================

@handle_exceptions()
@router.post("/{company_id}/enrich-apollo")
async def enrich_company_from_apollo(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Enrich company with Apollo data (uses 1 credit).

    Fetches revenue, funding, tech stack, and other data from Apollo.
    Company must have a domain.

    Args:
        company_id: Company ID to enrich

    Returns:
        {
            "status": "success",
            "message": "Company enriched with Apollo data",
            "data": {...enriched company...}
        }

    Raises:
        ValidationException: If company has no domain or insufficient credits
        SystemOperationException: If Apollo API fails
    """
    company_manager = get_company_manager()
    company = await company_manager.enrich_from_apollo(
        company_id=company_id,
        user_id=current_user.user_id
    )

    return {
        "status": "success",
        "message": "Company enriched with Apollo data",
        "data": company
    }


@handle_exceptions()
@router.post("/{company_id}/fetch-apollo-jobs")
async def fetch_apollo_jobs(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Fetch job postings from Apollo (uses 1 credit).

    Company must be enriched with Apollo first.

    Args:
        company_id: Company ID

    Returns:
        {
            "status": "success",
            "message": "Fetched 12 jobs from Apollo",
            "data": [...jobs...]
        }

    Raises:
        ValidationException: If company not enriched or insufficient credits
        SystemOperationException: If Apollo API fails
    """
    company_manager = get_company_manager()
    jobs = await company_manager.fetch_apollo_jobs(
        company_id=company_id,
        user_id=current_user.user_id
    )

    return {
        "status": "success",
        "message": f"Fetched {len(jobs)} jobs from Apollo",
        "data": jobs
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
    from melting.core.jobs import get_job_manager

    job_manager = get_job_manager()
    jobs = await job_manager.find_jobs_for_company(company_id)

    return {
        "status": "success",
        "message": f"Found {len(jobs)} jobs",
        "data": {"jobs": jobs}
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

    contacts = await contact_manager.find_contacts_for_company(company_id)

    return {
        "status": "success",
        "message": f"Found {len(contacts)} contacts",
        "data": {"contacts": contacts}
    }
