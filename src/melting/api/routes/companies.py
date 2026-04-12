"""
Companies API Routes - V2

Global company entities and nested resources (jobs, contacts, news, research).
These are not user-specific - companies are shared across all users.

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
Routes just use get_current_user() to access user context when needed.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.company_manager import company_manager
from melting.infra.sse import SSEChannel

router = APIRouter()


# =============================================================================
# SSE CHANNELS
# =============================================================================

job_scrape_channel = SSEChannel("job_scrape")
job_enrich_channel = SSEChannel("job_enrich")


async def publish_job_scrape_event(company_id: str, event: dict) -> None:
    """Publish job scrape event to SSE subscribers."""
    await job_scrape_channel.publish(company_id, event)


async def publish_job_enrich_event(job_id: str, event: dict) -> None:
    """Publish job enrichment event to SSE subscribers."""
    await job_enrich_channel.publish(job_id, event)


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class CreateCompanyRequest(BaseModel):
    """Create company by domain request"""

    domain: str


class ContactSearchRequest(BaseModel):
    """Contact search request"""

    title_keywords: Optional[List[str]] = None


class UpdateCompanyRequest(BaseModel):
    """Update company fields"""

    career_page_url: Optional[str] = None


# =============================================================================
# JOBS (must be before /{company_id} to avoid route conflicts)
# =============================================================================


@router.get("/jobs/recommended")
@handle_exceptions
async def get_recommended_jobs(
    current_user: RequestContext = Depends(get_current_user),
    limit: int = Query(200, ge=1, le=500),
) -> Dict[str, Any]:
    """Get jobs from all companies the user is tracking."""
    jobs = await company_manager.get_recommended_jobs(
        user_id=current_user.user_id,
        limit=limit,
    )

    return {
        "status": "success",
        "data": jobs,
    }


@router.get("/jobs/{job_id}")
@handle_exceptions
async def get_job(job_id: str) -> Dict[str, Any]:
    """Fetch job details including enrichment data and company info."""
    job = await company_manager.get_job(job_id)
    company = await company_manager.get(job.company_id)

    # Build response with company info (consistent with FullTrackedJob)
    job_data = job.model_dump()
    if company:
        job_data["company"] = {
            "id": company.id,
            "name": company.name,
            "domain": company.domain,
            "logo_url": company.logo_url,
        }

    return {
        "status": "success",
        "data": job_data,
    }


@router.post("/jobs/{job_id}/enrich")
@handle_exceptions
async def enrich_job(job_id: str) -> Dict[str, Any]:
    """
    Trigger job detail enrichment via scraper.

    Fetches full job description and extracts structured data.
    Subscribe to GET /jobs/{job_id}/enrich/events for real-time results.
    """
    result = await company_manager.trigger_job_enrichment(job_id)

    return {
        "status": "success",
        "message": "Job enrichment queued",
        "data": result,
    }


@router.get("/jobs/{job_id}/enrich/events")
async def job_enrich_events(job_id: str, request: Request):
    """SSE endpoint for job enrichment completion events."""
    return job_enrich_channel.create_response(job_id, request)


# =============================================================================
# CONTACTS (must be before /{company_id} to avoid route conflicts)
# =============================================================================


@router.get("/contacts/{contact_id}")
@handle_exceptions
async def get_contact(contact_id: str) -> Dict[str, Any]:
    """Fetch contact details including enrichment data."""
    contact = await company_manager.get_contact(contact_id)

    return {
        "status": "success",
        "data": contact,
    }


@router.post("/contacts/{contact_id}/enrich")
@handle_exceptions
async def enrich_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Enrich contact with Apollo data (email, phone, history)."""
    contact = await company_manager.enrich_contact(contact_id, current_user.user_id)

    return {
        "status": "success",
        "message": "Contact enriched",
        "data": contact,
    }


# =============================================================================
# COMPANY CRUD
# =============================================================================


@router.get("")
@handle_exceptions
async def search_companies(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    include_apollo: bool = Query(False, description="Also search Apollo if no local results"),
) -> Dict[str, Any]:
    """
    Search companies by name.

    - include_apollo=false (default): Local DB only (use for typeahead)
    - include_apollo=true: Also searches Apollo API (use on Enter/Search button)

    Results include 'source' field: 'local' or 'apollo'.
    Apollo search is FREE - no credits consumed.
    """
    companies = await company_manager.search(query=q, limit=limit, include_apollo=include_apollo)

    return {
        "status": "success",
        "data": companies,
    }


@router.post("")
@handle_exceptions
async def create_company(
    request: CreateCompanyRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Create company by domain (or return existing).

    Enriches with Apollo data if creating new.
    """
    company = await company_manager.create(domain=request.domain, user_id=current_user.user_id)

    return {
        "status": "success",
        "data": company,
    }


@router.get("/{company_id}")
@handle_exceptions
async def get_company(company_id: str) -> Dict[str, Any]:
    """Get company by ID with full details."""
    company = await company_manager.get(company_id)

    return {
        "status": "success",
        "data": company,
    }


@router.patch("/{company_id}/career-page")
@handle_exceptions
async def update_company_career_page(
    company_id: str,
    request: UpdateCompanyRequest,
) -> Dict[str, Any]:
    """
    Update company's career page URL.

    URL is validated against blacklist (LinkedIn, Indeed, etc. are rejected).
    """
    company = await company_manager.update(
        company_id,
        career_page_url=request.career_page_url,
    )

    return {
        "status": "success",
        "data": company,
    }


# =============================================================================
# COMPANY NESTED RESOURCES (jobs, contacts under company)
# =============================================================================


@router.get("/{company_id}/jobs")
@handle_exceptions
async def get_company_jobs(
    company_id: str,
    department: Optional[str] = None,
    active_only: bool = True,
    limit: int = Query(100, ge=1, le=500),
) -> Dict[str, Any]:
    """Get jobs at a company."""
    jobs = await company_manager.get_jobs(
        company_id=company_id,
        department=department,
        active_only=active_only,
        limit=limit,
    )

    return {
        "status": "success",
        "data": jobs,
    }


@router.post("/{company_id}/jobs/discover")
@handle_exceptions
async def discover_jobs(company_id: str) -> Dict[str, Any]:
    """
    Trigger job discovery via scraper microservice.

    Scrapes company's career page and populates jobs table.
    Subscribe to GET /{company_id}/jobs/events for real-time results.
    """
    result = await company_manager.trigger_job_discovery(company_id)

    return {
        "status": "success",
        "message": "Job discovery queued",
        "data": result,
    }


@router.get("/{company_id}/jobs/events")
async def job_scrape_events(company_id: str, request: Request):
    """SSE endpoint for job scrape completion events."""
    return job_scrape_channel.create_response(company_id, request)


@router.get("/{company_id}/contacts")
@handle_exceptions
async def get_company_contacts(
    company_id: str,
    title_filter: Optional[str] = None,
    limit: int = Query(100, ge=1, le=2000),
) -> Dict[str, Any]:
    """Get contacts at a company."""
    contacts = await company_manager.get_contacts(
        company_id=company_id,
        title_filter=title_filter,
        limit=limit,
    )

    return {
        "status": "success",
        "data": contacts,
    }


@router.post("/{company_id}/contacts/search")
@handle_exceptions
async def search_contacts(
    company_id: str,
    request: ContactSearchRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Search for contacts at company via Apollo.

    Populates contacts table with discovered contacts.
    """
    result = await company_manager.trigger_contact_search(
        company_id=company_id,
        user_id=current_user.user_id,
        title_keywords=request.title_keywords,
    )

    return {
        "status": "success",
        "message": "Contact search complete",
        "data": result,
    }


# =============================================================================
# NEWS
# =============================================================================


@router.get("/{company_id}/news")
@handle_exceptions
async def get_company_news(
    company_id: str,
    limit: int = Query(10, ge=1, le=50),
) -> Dict[str, Any]:
    """Get news articles for a company."""
    news = await company_manager.get_news(company_id, limit=limit)

    return {
        "status": "success",
        "data": news,
    }


# =============================================================================
# RESEARCH
# =============================================================================


@router.get("/{company_id}/research")
@handle_exceptions
async def get_company_research(company_id: str) -> Dict[str, Any]:
    """Get research report for a company."""
    research = await company_manager.get_research(company_id)

    if not research:
        return {
            "status": "success",
            "data": None,
        }

    # Flatten: merge report fields into top level for frontend
    return {
        "status": "success",
        "data": {
            "company_id": research.company_id,
            "generated_at": research.generated_at.isoformat(),
            **research.report,
        },
    }


@router.get("/{company_id}/culture")
@handle_exceptions
async def get_company_culture(company_id: str) -> Dict[str, Any]:
    from melting.core.culture_manager import culture_manager

    review = await culture_manager.get_review(company_id)

    if not review:
        return {"status": "success", "data": None}

    return {
        "status": "success",
        "data": {
            "company_id": review.company_id,
            "vibe_tags": review.vibe_tags,
            "summary": review.summary,
            "pros": review.pros,
            "cons": review.cons,
            "confidence_score": review.confidence_score,
            "sources_used": review.sources_used,
            "source_urls": review.source_urls,
            "generated_at": review.generated_at.isoformat(),
            "review_status": review.status,
        },
    }


@router.post("/{company_id}/culture/generate")
@handle_exceptions
async def trigger_culture_analysis(company_id: str) -> Dict[str, Any]:
    from melting.core.culture_manager import culture_manager

    result = await culture_manager.trigger_analysis(company_id)
    return {"status": "success", "data": result.model_dump(exclude_none=True)}
