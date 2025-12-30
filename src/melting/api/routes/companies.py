"""API routes for companies, jobs, contacts, and discovery"""
import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.company import company_manager
from melting.core.exceptions import AuthorizationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach import outreach_manager
from melting.core.pipeline_manager import pipeline_manager
from melting.tasks import company_sourcing

# Multiple routers for different prefixes
companies_router = APIRouter(prefix="/api/companies", tags=["companies"])
jobs_router = APIRouter(prefix="/api/jobs", tags=["jobs"])
contacts_router = APIRouter(prefix="/api/contacts", tags=["contacts"])


# ============================================
# SSE STATE MANAGEMENT
# ============================================

@dataclass
class SSEState:
    """
    SSE state for a company's job scrape events.

    Stores both the event queue and last event for race condition handling
    (when webhook arrives before client connects).
    """
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    last_event: Optional[dict] = None
    last_event_time: float = field(default_factory=time.time)  # Set to now to prevent immediate cleanup
    created_at: float = field(default_factory=time.time)

    def is_last_event_valid(self, ttl_seconds: float = 60.0) -> bool:
        """Check if last event is still valid (within TTL)."""
        if self.last_event is None:
            return False
        return (time.time() - self.last_event_time) < ttl_seconds


# Global SSE state storage
_sse_states: Dict[str, SSEState] = {}
_sse_lock = asyncio.Lock()

# Cleanup stale states older than 5 minutes
STALE_STATE_TTL_SECONDS = 300


async def _get_sse_state(company_id: str) -> SSEState:
    """Get or create SSE state for a company."""
    async with _sse_lock:
        # Cleanup stale states while we have the lock
        now = time.time()
        stale_keys = [
            k for k, v in _sse_states.items()
            if v.queue.empty() and (now - v.last_event_time) > STALE_STATE_TTL_SECONDS
        ]
        for k in stale_keys:
            del _sse_states[k]

        if company_id not in _sse_states:
            _sse_states[company_id] = SSEState()
        return _sse_states[company_id]


async def publish_job_event(company_id: str, event: dict) -> None:
    """
    Publish event to SSE subscribers.

    Called by company_manager when scrape completes.
    Also stores the event so late-connecting clients can receive it.
    """
    state = await _get_sse_state(company_id)
    state.last_event = event
    state.last_event_time = time.time()
    await state.queue.put(event)
    app_logger.info(f"Published SSE event for company {company_id}: {event.get('status')}")


# ============================================
# SSE STATE MANAGEMENT - JOB ENRICHMENT
# ============================================

# Separate storage for job enrichment events (keyed by job_id)
_job_enrich_sse_states: Dict[str, SSEState] = {}
_job_enrich_sse_lock = asyncio.Lock()


async def _get_job_enrich_sse_state(job_id: str) -> SSEState:
    """Get or create SSE state for job enrichment."""
    async with _job_enrich_sse_lock:
        # Cleanup stale states while we have the lock
        now = time.time()
        stale_keys = [
            k for k, v in _job_enrich_sse_states.items()
            if v.queue.empty() and (now - v.last_event_time) > STALE_STATE_TTL_SECONDS
        ]
        for k in stale_keys:
            del _job_enrich_sse_states[k]

        if job_id not in _job_enrich_sse_states:
            _job_enrich_sse_states[job_id] = SSEState()
        return _job_enrich_sse_states[job_id]


async def publish_job_enrich_event(job_id: str, event: dict) -> None:
    """
    Publish job enrichment event to SSE subscribers.

    Called by company_manager when job enrichment completes or fails.
    Also stores the event so late-connecting clients can receive it.
    """
    state = await _get_job_enrich_sse_state(job_id)
    state.last_event = event
    state.last_event_time = time.time()
    await state.queue.put(event)
    app_logger.info(f"Published job enrich SSE event for job {job_id}: {event.get('status')}")


# ============================================
# SSE STATE MANAGEMENT - COMPANY RESEARCH
# ============================================

# Separate storage for research events (keyed by company_id)
_research_sse_states: Dict[str, SSEState] = {}
_research_sse_lock = asyncio.Lock()


async def _get_research_sse_state(company_id: str) -> SSEState:
    """Get or create SSE state for company research."""
    async with _research_sse_lock:
        # Cleanup stale states while we have the lock
        now = time.time()
        stale_keys = [
            k for k, v in _research_sse_states.items()
            if v.queue.empty() and (now - v.last_event_time) > STALE_STATE_TTL_SECONDS
        ]
        for k in stale_keys:
            del _research_sse_states[k]

        if company_id not in _research_sse_states:
            _research_sse_states[company_id] = SSEState()
        return _research_sse_states[company_id]


async def publish_research_event(company_id: str, event: dict) -> None:
    """
    Publish research event to SSE subscribers.

    Called when research generation completes or fails.
    Also stores the event so late-connecting clients can receive it.
    """
    state = await _get_research_sse_state(company_id)
    state.last_event = event
    state.last_event_time = time.time()
    await state.queue.put(event)
    app_logger.info(f"Published research SSE event for company {company_id}: {event.get('status')}")


# ============================================
# SSE STATE MANAGEMENT - NEWS DISCOVERY
# ============================================

# Separate storage for news discovery events (keyed by company_id)
_news_sse_states: Dict[str, SSEState] = {}
_news_sse_lock = asyncio.Lock()


async def _get_news_sse_state(company_id: str) -> SSEState:
    """Get or create SSE state for news discovery."""
    async with _news_sse_lock:
        # Cleanup stale states while we have the lock
        now = time.time()
        stale_keys = [
            k for k, v in _news_sse_states.items()
            if v.queue.empty() and (now - v.last_event_time) > STALE_STATE_TTL_SECONDS
        ]
        for k in stale_keys:
            del _news_sse_states[k]

        if company_id not in _news_sse_states:
            _news_sse_states[company_id] = SSEState()
        return _news_sse_states[company_id]


async def publish_news_event(company_id: str, event: dict) -> None:
    """
    Publish news discovery event to SSE subscribers.

    Called when news discovery completes or fails.
    Also stores the event so late-connecting clients can receive it.
    """
    state = await _get_news_sse_state(company_id)
    state.last_event = event
    state.last_event_time = time.time()
    await state.queue.put(event)
    app_logger.info(f"Published news SSE event for company {company_id}: {event.get('status')}")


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
# REQUEST MODELS - JOBS
# ============================================

class TrackJobRequest(BaseModel):
    status: Optional[str] = "interested"
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class UpdateJobTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


# ============================================
# REQUEST MODELS - CONTACTS
# ============================================

class TrackContactRequest(BaseModel):
    status: Optional[str] = "researching"
    notes: Optional[str] = None
    last_activity_date: Optional[datetime] = None
    next_followup_date: Optional[datetime] = None


class UpdateContactTrackingRequest(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    last_activity_date: Optional[datetime] = None
    next_followup_date: Optional[datetime] = None


class EnrichContactRequest(BaseModel):
    reveal_personal_emails: bool = False
    reveal_phone_number: bool = False


# ============================================
# COMPANY STATIC ROUTES (must come before /{company_id})
# ============================================

@handle_exceptions()
@companies_router.post("/search")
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
    companies = await company_manager.search(query, limit=limit, include_apollo=True)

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
    """
    Select an Apollo search result, enrich it, and save to local DB.

    Args:
        apollo_id: Apollo organization ID from search results
        domain: Company domain (e.g., 'stripe.com')

    Returns:
        Enriched company saved to local DB
    """
    existing = await company_manager.get_by_domain(request.domain)
    if existing:
        existing["source"] = "local"
        return {"status": "success", "data": existing}

    company = await company_manager.create(
        name=request.domain,
        domain=request.domain,
        apollo_organization_id=request.apollo_id,
    )
    enriched = await company_manager.get_intel(current_user.user_id, company["id"])
    enriched["source"] = "local"

    return {
        "status": "success",
        "data": enriched
    }


@handle_exceptions()
@companies_router.get("/tracked")
async def get_tracked_companies(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all companies user is tracking"""
    result = await pipeline_manager.get_tracked_companies(
        user_id=current_user.user_id,
        status=status
    )

    for company in result["companies"]:
        company["source"] = "local"

    return {
        "status": "success",
        "data": result["companies"]
    }


@handle_exceptions()
@companies_router.post("/discovery/run")
async def run_discovery_pipeline(
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Manually trigger the full company discovery pipeline (admin only)."""
    if not current_user.is_admin:
        raise AuthorizationException("Admin access required")

    app_logger.info(f"Admin {current_user.user_id} manually triggered discovery pipeline")

    async def run_pipeline():
        try:
            await company_sourcing.run_daily_sourcing()
            app_logger.info("Discovery pipeline completed successfully")
        except Exception as e:
            app_logger.error(f"Discovery pipeline failed: {e}", exc_info=True)

    asyncio.create_task(run_pipeline())

    return {"status": "success", "message": "Pipeline started in background"}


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

    company = await company_manager.get(company_id)
    jobs_result = await company_manager.get_jobs(user_id, company_id)
    contacts_result = await company_manager.get_contacts(user_id, company_id)
    messages_count = await outreach_manager.get_messages_count(user_id, company_id)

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
    tracking = await pipeline_manager.track_company(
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
    await pipeline_manager.untrack_company(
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
    updated = await pipeline_manager.update_company_tracking(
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
            "source": result["source"],
        }
    }


@companies_router.get("/{company_id}/jobs/events")
async def job_scrape_events(company_id: str, request: Request):
    """
    SSE endpoint for job scrape completion events.

    Frontend subscribes when scrape is in progress (status=queued).
    Receives event when scrape completes or fails.

    Event format:
        - Success: {"status": "success", "job_count": 15}
        - Failure: {"status": "failed", "error": "No career page found"}

    Handles race condition: if webhook arrived before client connected,
    immediately returns the cached last event (if within TTL).
    """
    state = await _get_sse_state(company_id)
    app_logger.info(f"SSE connection opened for company {company_id}, last_event_valid={state.is_last_event_valid()}")

    async def event_generator():
        # Check if we missed the event (race condition handling)
        if state.is_last_event_valid():
            event = state.last_event
            app_logger.info(f"SSE returning cached event for {company_id}: {event}")
            yield f"event: job_scrape\ndata: {json.dumps(event, default=str)}\n\n"
            if event.get("status") in ("success", "failed"):
                return

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    # Wait for event with timeout
                    event = await asyncio.wait_for(state.queue.get(), timeout=30)
                    yield f"event: job_scrape\ndata: {json.dumps(event, default=str)}\n\n"

                    # After receiving completion event, close connection
                    if event.get("status") in ("success", "failed"):
                        break

                except asyncio.TimeoutError:
                    # Send keepalive comment
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:  # noqa: ignore principle linter - SSE client disconnect is expected
            app_logger.debug(f"SSE client disconnected for company {company_id}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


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
            "source": result["source"],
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
            result = await company_manager.generate_research_report(company_id)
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
    """
    SSE endpoint for research report generation events.

    Frontend subscribes when generation is started.
    Receives event when research completes or fails.

    Event format:
        - Success: {"status": "success", "data": {...report...}}
        - Failure: {"status": "failed", "error": "Error message"}

    Handles race condition: if generation completed before client connected,
    immediately returns the cached last event (if within TTL).
    """
    state = await _get_research_sse_state(company_id)
    app_logger.info(f"SSE connection opened for research {company_id}, last_event_valid={state.is_last_event_valid()}")

    async def event_generator():
        # Check if we missed the event (race condition handling)
        if state.is_last_event_valid():
            event = state.last_event
            app_logger.info(f"SSE returning cached research event for {company_id}: {event.get('status')}")
            yield f"event: research\ndata: {json.dumps(event, default=str)}\n\n"
            if event.get("status") in ("success", "failed"):
                return

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    # Wait for event with timeout
                    event = await asyncio.wait_for(state.queue.get(), timeout=30)
                    yield f"event: research\ndata: {json.dumps(event, default=str)}\n\n"

                    # After receiving completion event, close connection
                    if event.get("status") in ("success", "failed"):
                        break

                except asyncio.TimeoutError:
                    # Send keepalive comment
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:  # noqa: SSE client disconnect is expected
            app_logger.debug(f"SSE client disconnected for research {company_id}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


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
    """
    SSE endpoint for news discovery completion events.

    Frontend subscribes when discovery is in progress.
    Receives event when discovery completes or fails.

    Event format:
        - Success: {"status": "completed", "article_count": 5}
        - Failure: {"status": "failed", "error": "No blog found"}

    Handles race condition: if webhook arrived before client connected,
    immediately returns the cached last event (if within TTL).
    """
    state = await _get_news_sse_state(company_id)
    app_logger.info(f"SSE connection opened for news {company_id}, last_event_valid={state.is_last_event_valid()}")

    async def event_generator():
        # Check if we missed the event (race condition handling)
        if state.is_last_event_valid():
            event = state.last_event
            app_logger.info(f"SSE returning cached news event for {company_id}: {event.get('status')}")
            yield f"event: news_discovery\ndata: {json.dumps(event, default=str)}\n\n"
            if event.get("status") in ("completed", "failed"):
                return

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    # Wait for event with timeout
                    event = await asyncio.wait_for(state.queue.get(), timeout=30)
                    yield f"event: news_discovery\ndata: {json.dumps(event, default=str)}\n\n"

                    # After receiving completion event, close connection
                    if event.get("status") in ("completed", "failed"):
                        break

                except asyncio.TimeoutError:
                    # Send keepalive comment
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:  # noqa: SSE client disconnect is expected
            app_logger.debug(f"SSE client disconnected for news {company_id}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


# ============================================
# JOB STATIC ROUTES (must come before /{job_id})
# ============================================

@handle_exceptions()
@jobs_router.get("/tracked")
async def get_tracked_jobs(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all jobs user is tracking"""
    jobs = await pipeline_manager.get_tracked_jobs(
        user_id=current_user.user_id,
        status=status
    )

    return {
        "status": "success",
        "data": jobs
    }


# ============================================
# JOB DYNAMIC ROUTES (/{job_id} must come after static routes)
# ============================================

@handle_exceptions()
@jobs_router.post("/{job_id}/track")
async def track_job(
    job_id: str,
    request: TrackJobRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a job for the current user"""
    tracking = await pipeline_manager.track_job(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
        notes=request.notes,
        applied_at=request.applied_at
    )

    return {
        "status": "success",
        "message": "Job tracked successfully",
        "data": tracking
    }


@handle_exceptions()
@jobs_router.delete("/{job_id}/track")
async def untrack_job(
    job_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a job"""
    await pipeline_manager.untrack_job(
        user_id=current_user.user_id,
        job_id=job_id
    )

    return {
        "status": "success",
        "message": "Job untracked successfully"
    }


@handle_exceptions()
@jobs_router.put("/{job_id}/track")
async def update_job_tracking(
    job_id: str,
    request: UpdateJobTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update job tracking status, notes, or applied_at"""
    tracking = await pipeline_manager.update_job_tracking(
        user_id=current_user.user_id,
        job_id=job_id,
        status=request.status,
        notes=request.notes,
        applied_at=request.applied_at
    )

    return {
        "status": "success",
        "message": "Job tracking updated successfully",
        "data": tracking
    }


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
    """
    SSE endpoint for job enrichment completion events.

    Frontend subscribes when enrichment is in progress.
    Receives event when enrichment completes or fails.

    Event format:
        - Success: {"status": "success", "job": {...}}
        - Failure: {"status": "failed", "error": "..."}

    Handles race condition: if webhook arrived before client connected,
    immediately returns the cached last event (if within TTL).
    """
    state = await _get_job_enrich_sse_state(job_id)
    app_logger.info(f"SSE connection opened for job enrich {job_id}, last_event_valid={state.is_last_event_valid()}")

    async def event_generator():
        # Check if we missed the event (race condition handling)
        if state.is_last_event_valid():
            event = state.last_event
            app_logger.info(f"SSE returning cached event for job enrich {job_id}: {event.get('status')}")
            yield f"event: job_enrich\ndata: {json.dumps(event, default=str)}\n\n"
            if event.get("status") in ("success", "failed"):
                return

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    # Wait for event with timeout
                    event = await asyncio.wait_for(state.queue.get(), timeout=30)
                    yield f"event: job_enrich\ndata: {json.dumps(event, default=str)}\n\n"

                    # After receiving completion event, close connection
                    if event.get("status") in ("success", "failed"):
                        break

                except asyncio.TimeoutError:
                    # Send keepalive comment
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:  # noqa: ignore principle linter - SSE client disconnect is expected
            app_logger.debug(f"SSE client disconnected for job enrich {job_id}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


# ============================================
# CONTACT STATIC ROUTES (must come before /{contact_id})
# ============================================

@handle_exceptions()
@contacts_router.get("/tracked")
async def get_tracked_contacts(
    status: Optional[str] = None,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get all contacts user is tracking"""
    contacts = await pipeline_manager.get_tracked_contacts(
        user_id=current_user.user_id,
        status=status
    )

    return {
        "status": "success",
        "data": contacts
    }


# ============================================
# CONTACT DYNAMIC ROUTES (/{contact_id} must come after static routes)
# ============================================

@handle_exceptions()
@contacts_router.post("/{contact_id}/track")
async def track_contact(
    contact_id: str,
    request: TrackContactRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Track a contact for the current user"""
    tracking = await pipeline_manager.track_contact(
        user_id=current_user.user_id,
        contact_id=contact_id,
        **request.model_dump()
    )

    return {
        "status": "success",
        "message": "Contact tracked successfully",
        "data": tracking
    }


@handle_exceptions()
@contacts_router.delete("/{contact_id}/track")
async def untrack_contact(
    contact_id: str,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Stop tracking a contact"""
    await pipeline_manager.untrack_contact(
        user_id=current_user.user_id,
        contact_id=contact_id
    )

    return {
        "status": "success",
        "message": "Contact untracked successfully"
    }


@handle_exceptions()
@contacts_router.put("/{contact_id}/track")
async def update_contact_tracking(
    contact_id: str,
    request: UpdateContactTrackingRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update contact tracking status or metadata"""
    updates = {k: v for k, v in request.model_dump().items() if v is not None}
    tracking = await pipeline_manager.update_contact_tracking(
        user_id=current_user.user_id,
        contact_id=contact_id,
        **updates
    )

    return {
        "status": "success",
        "message": "Contact tracking updated successfully",
        "data": tracking
    }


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
