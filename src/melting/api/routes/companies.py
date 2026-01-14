"""API routes for companies, jobs, contacts, and discovery"""
import asyncio
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.company import company_manager
from melting.core.company_lifecycle_manager import company_lifecycle_manager
from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.infrastructure.logging import app_logger
from melting.core.infrastructure.sse import SSEChannel
from melting.core.outreach import message_manager

# Multiple routers for different prefixes
companies_router = APIRouter(prefix="/api/companies", tags=["companies"])
jobs_router = APIRouter(prefix="/api/jobs", tags=["jobs"])
contacts_router = APIRouter(prefix="/api/contacts", tags=["contacts"])


# ============================================
# SSE CHANNELS
# ============================================

job_scrape_channel = SSEChannel("job_scrape")
job_enrich_channel = SSEChannel("job_enrich")
research_channel = SSEChannel("research")
news_channel = SSEChannel("news_discovery", completion_statuses={"completed", "failed"})


# Public publish functions (called by webhooks/managers)
async def publish_job_event(company_id: str, event: dict) -> None:
    """Publish job scrape event to SSE subscribers."""
    await job_scrape_channel.publish(company_id, event)


async def publish_job_enrich_event(job_id: str, event: dict) -> None:
    """Publish job enrichment event to SSE subscribers."""
    await job_enrich_channel.publish(job_id, event)


async def publish_research_event(company_id: str, event: dict) -> None:
    """Publish research event to SSE subscribers."""
    await research_channel.publish(company_id, event)


async def publish_news_event(company_id: str, event: dict) -> None:
    """Publish news discovery event to SSE subscribers."""
    await news_channel.publish(company_id, event)


# ============================================
# REQUEST MODELS - COMPANIES
# ============================================

class SelectApolloCompanyRequest(BaseModel):
    apollo_id: str
    domain: str


class TrackCompanyRequest(BaseModel):
    status: Optional[str] = "researching"
    notes: Optional[str] = None


class UpdateCompanyTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


# ============================================
# REQUEST MODELS - CONTACTS
# ============================================

class EnrichContactRequest(BaseModel):
    reveal_personal_emails: bool = False
    reveal_phone_number: bool = False


class UpdateContactRelationshipRequest(BaseModel):
    notes: Optional[str] = None
    tags: Optional[list[str]] = None
    how_we_met: Optional[str] = None
    can_refer_me: Optional[bool] = None
    is_starred: Optional[bool] = None
    is_engaged: Optional[bool] = None


# ============================================
# COMPANY STATIC ROUTES (must come before /{company_id})
# ============================================

@handle_exceptions()
@companies_router.post("/search")
async def search_companies(
    query: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    include_apollo: bool = Query(False, description="Search Apollo if no local results")
) -> Dict[str, Any]:
    """
    Search companies by name.

    - include_apollo=false (default): Local DB only (use for typeahead)
    - include_apollo=true: Falls back to Apollo API (use on Enter/Search button)
    """
    companies = await company_manager.search(query, limit=limit, include_apollo=include_apollo)

    return {
        "status": "success",
        "data": companies
    }


@handle_exceptions()
@companies_router.post("/apollo/select")
async def select_apollo_company(
    request: SelectApolloCompanyRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Select a company by domain - returns existing or creates with Apollo enrichment."""
    company = await company_manager.create(request.domain)
    company["source"] = "local"
    return {"status": "success", "data": company}


@handle_exceptions()
@companies_router.get("/tracked")
async def get_tracked_companies(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all companies user is tracking"""
    result = await company_lifecycle_manager.get_tracked_companies(
        user_id=current_user.user_id,
        status=status
    )

    for company in result["companies"]:
        company["source"] = "local"

    return {
        "status": "success",
        "data": result["companies"]
    }


# ============================================
# COMPANY DYNAMIC ROUTES (/{company_id} must come after static routes)
# ============================================

@handle_exceptions()
@companies_router.get("/{company_id}")
async def get_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get company by ID with jobs and contacts (includes user tracking status)"""
    user_id = current_user.user_id

    company, jobs_result, contacts_result, messages_count = await asyncio.gather(
        company_manager.get(company_id),
        company_manager.get_jobs(user_id, company_id),
        company_manager.get_contacts(user_id, company_id),
        message_manager.get_messages_count(user_id, company_id),
    )

    return {
        "status": "success",
        "data": {
            **company,
            "jobs": jobs_result["jobs"],
            "contacts": contacts_result["contacts"],
            "messages_count": messages_count,
        }
    }


@handle_exceptions()
@companies_router.post("/{company_id}/track")
async def track_company(
    company_id: str,
    request: TrackCompanyRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a company for the current user"""
    tracking = await company_lifecycle_manager.track_company(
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
@companies_router.delete("/{company_id}/track")
async def untrack_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a company"""
    await company_lifecycle_manager.untrack_company(
        user_id=current_user.user_id,
        company_id=company_id
    )

    return {
        "status": "success",
        "message": "Company untracked successfully"
    }


@handle_exceptions()
@companies_router.put("/{company_id}/track")
async def update_company_tracking(
    company_id: str,
    request: UpdateCompanyTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update company tracking status or notes"""
    updated = await company_lifecycle_manager.update_company_tracking(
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
@companies_router.get("/{company_id}/jobs")
async def get_company_jobs(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get jobs for a company (cached, no discovery)"""
    result = await company_manager.get_jobs(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": {
            "jobs": result["jobs"],
            "count": result["count"],
        }
    }


@handle_exceptions()
@companies_router.post("/{company_id}/jobs/discover")
async def discover_company_jobs(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Discover jobs for a company (triggers scraper microservice).

    Queues a scrape request. Results arrive via webhook and SSE.
    """
    result = await company_manager.find_jobs(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "jobs": result["jobs"],
            "count": result["count"],
        }
    }


@companies_router.get("/{company_id}/jobs/events")
async def job_scrape_events(company_id: str, request: Request):
    """SSE endpoint for job scrape completion events."""
    return job_scrape_channel.create_response(company_id, request)


@handle_exceptions()
@companies_router.get("/{company_id}/contacts")
async def get_company_contacts(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get contacts for a company (cached, no discovery)"""
    result = await company_manager.get_contacts(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": {
            "contacts": result["contacts"],
            "count": result["count"],
        }
    }


@handle_exceptions()
@companies_router.post("/{company_id}/contacts/discover")
async def discover_company_contacts(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Discover contacts for a company via Apollo.

    Searches Apollo for people at the company and creates contacts.
    """
    result = await company_manager.find_contacts(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "contacts": result["contacts"],
            "count": result["count"],
        }
    }


@handle_exceptions()
@companies_router.get("/{company_id}/research")
async def get_company_research(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get existing research report for a company.

    Returns the structured report with sections, generated_at timestamp,
    and staleness indicator (is_stale=True if older than 7 days).
    """
    result = await company_manager.get_research_report(company_id)

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@companies_router.post("/{company_id}/research")
async def generate_company_research(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Start generating a research report for a company using Claude web search.

    Returns immediately with status "generating". Subscribe to the SSE endpoint
    at GET /{company_id}/research/events to receive the report when ready.

    If a fresh report exists (< 7 days old), returns the cached report immediately.
    """
    # Capture user_id before background task (contextvars not available in background)
    user_id = current_user.user_id

    # Check for cached fresh report first
    cached = await company_manager.get_research_report(company_id)
    has_report = "report" in cached and cached["report"]
    is_fresh = "is_stale" in cached and not cached["is_stale"]
    if has_report and is_fresh:
        return {
            "status": "success",
            "data": cached
        }

    # Start background task for generation
    async def generate_and_publish():
        try:
            result = await company_manager.generate_research_report(user_id, company_id)
            await publish_research_event(company_id, {
                "status": "success",
                "data": result
            })
        except Exception as e:
            app_logger.error(f"Research generation failed for {company_id}: {e}")
            await publish_research_event(company_id, {
                "status": "failed",
                "error": str(e)
            })

    asyncio.create_task(generate_and_publish())

    return {
        "status": "success",
        "message": "Research generation started",
        "data": {"generating": True}
    }


@companies_router.get("/{company_id}/research/events")
async def research_events(company_id: str, request: Request):
    """SSE endpoint for research report generation events."""
    return research_channel.create_response(company_id, request)


# ============================================
# COMPANY NEWS ROUTES
# ============================================

@handle_exceptions()
@companies_router.get("/{company_id}/news")
async def get_company_news(
    company_id: str,
    limit: int = Query(10, ge=1, le=50),
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get cached news articles for a company.

    Returns articles with summaries, blog URL, and discovery status.
    """
    result = await company_manager.get_news(company_id, limit=limit)

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@companies_router.post("/{company_id}/news/discover")
async def discover_company_news(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Trigger news/blog discovery for a company.

    Queues a crawl request. Subscribe to SSE endpoint for completion.
    """
    result = await company_manager.queue_news_discovery(company_id)

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "discovery_status": result["status"],
            "job_id": result.get("job_id"),
        }
    }


@companies_router.get("/{company_id}/news/events")
async def news_discovery_events(company_id: str, request: Request):
    """SSE endpoint for news discovery completion events."""
    return news_channel.create_response(company_id, request)


# ============================================
# JOB ROUTES
# Note: Job tracking endpoints moved to /api/pipeline/jobs/*
# ============================================

@handle_exceptions()
@jobs_router.post("/{job_id}/enrich")
async def enrich_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Trigger job detail enrichment via LLM extraction.

    Queues a scrape request. Subscribe to SSE endpoint for completion.

    Flow:
    1. If already enriched: returns job with job_details immediately
    2. If enrichment in progress: returns current status
    3. If new: queues scrape, returns job with enrichment_status='in_progress'

    Use GET /api/jobs/{job_id}/enrich/events for real-time updates.
    """
    result = await company_manager.enrich_job(
        job_id=job_id,
        user_id=current_user.user_id,
    )

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "job": result["job"],
            "enrichment_queued": result["enrichment_queued"],
        }
    }


@jobs_router.get("/{job_id}/enrich/events")
async def job_enrich_events(job_id: str, request: Request):
    """SSE endpoint for job enrichment completion events."""
    return job_enrich_channel.create_response(job_id, request)


# ============================================
# CONTACT ROUTES
# ============================================

@handle_exceptions()
@contacts_router.post("/{contact_id}/enrich")
async def enrich_contact(
    contact_id: str,
    request: EnrichContactRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Enrich existing contact with Apollo data (uses 1 credit).

    Args:
        contact_id: Contact ID to enrich
        reveal_personal_emails: Include personal email addresses
        reveal_phone_number: Include phone numbers

    Returns:
        Enriched contact data
    """
    contact = await company_manager.enrich_contact(
        contact_id=contact_id,
        user_id=current_user.user_id,
        **request.model_dump()
    )

    return {
        "status": "success",
        "message": "Contact enriched with Apollo data",
        "data": contact
    }


@handle_exceptions()
@contacts_router.get("/{contact_id}/relationship")
async def get_contact_relationship(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get user's relationship data for a contact.

    Returns notes, tags, how_we_met, can_refer_me, is_starred.
    """
    relationship = await contact_relationship_manager.get_contact_relationship(
        user_id=current_user.user_id,
        contact_id=contact_id
    )
    return {
        "status": "success",
        "data": relationship
    }


@handle_exceptions()
@contacts_router.put("/{contact_id}/relationship")
async def update_contact_relationship(
    contact_id: str,
    request: UpdateContactRelationshipRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Update user's relationship data for a contact.

    All fields are optional - only provided fields will be updated.
    """
    relationship = await contact_relationship_manager.update_contact_relationship(
        user_id=current_user.user_id,
        contact_id=contact_id,
        **request.model_dump()
    )
    return {
        "status": "success",
        "message": "Relationship updated",
        "data": relationship
    }


@handle_exceptions()
@contacts_router.post("/{contact_id}/relationship/toggle-starred")
async def toggle_contact_starred(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Toggle starred status for a contact."""
    relationship = await contact_relationship_manager.toggle_contact_starred(
        user_id=current_user.user_id,
        contact_id=contact_id
    )
    return {
        "status": "success",
        "data": relationship
    }


@handle_exceptions()
@contacts_router.post("/{contact_id}/relationship/toggle-engaged")
async def toggle_contact_engaged(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Toggle engaged status for a contact.

    Engaged status is typically set automatically when a contact responds
    to an outreach sequence, but can be manually toggled by user.
    """
    relationship = await contact_relationship_manager.toggle_contact_engaged(
        user_id=current_user.user_id,
        contact_id=contact_id
    )
    return {
        "status": "success",
        "data": relationship
    }


# ============================================
# ENGAGED CONTACTS ROUTE
# ============================================

@handle_exceptions()
@companies_router.get("/{company_id}/engaged")
async def get_engaged_contacts_for_company(
    company_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Get engaged contacts for a company.

    Returns contacts who have responded to outreach sequences.
    Engaged status is set when a contact replies to a sequence email.
    """
    engaged_contacts = await contact_relationship_manager.get_engaged_contacts_for_company(
        user_id=current_user.user_id,
        company_id=company_id,
    )

    return {
        "status": "success",
        "data": {
            "contacts": engaged_contacts,
            "count": len(engaged_contacts),
        }
    }
