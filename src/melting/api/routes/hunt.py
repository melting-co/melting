"""API routes for Hunt feature - Job and Contact Discovery"""
import asyncio
import json
from typing import Any, Dict

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.infrastructure.logging import app_logger

router = APIRouter(prefix="/api/hunt", tags=["hunt"])

# Freshness windows for hunt feature
JOBS_FRESHNESS_DAYS = 1  # Re-scrape jobs if older than 1 day
CONTACTS_FRESHNESS_DAYS = 7  # Re-discover contacts if older than 7 days


# =============================================================================
# SSE Helper
# =============================================================================


def _sse_event(event_type: str, data: Dict[str, Any]) -> str:
    """Format an SSE event."""
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


# =============================================================================
# SSE Generator
# =============================================================================


async def hunt_event_generator(user_id: str, company_id: str):
    """
    Generate SSE events for hunt (job + contact discovery).

    Orchestration steps:
    1. Enrich company (if missing apollo_organization_id)
    2. Track company (if not already tracked)
    3. Discover jobs (with 1-day freshness check)
    4. Discover contacts (with 7-day freshness check)
    5. Run Job Discovery + Contact Discovery agents in parallel

    Yields SSE-formatted events:
    - hunt_started: Hunt has begun
    - step: Progress update for orchestration steps
    - job_match: A matched job was found
    - contact_match: A recommended contact was found
    - hunt_complete: Hunt finished
    - error: An error occurred
    """
    from melting.agents.contact_discovery_agent import run_contact_discovery
    from melting.agents.job_discovery_agent import run_job_discovery
    from melting.core.company import company_manager
    from melting.core.pipeline_manager import pipeline_manager

    try:
        # Mark hunt as in progress
        await pipeline_manager.set_hunt_in_progress(user_id, company_id, True)

        # Signal hunt started
        yield _sse_event("hunt_started", {"company_id": company_id})

        # =====================================================================
        # Step 1: Enrich company if needed
        # =====================================================================
        company = await company_manager.get(company_id)

        if not company.get("apollo_organization_id"):
            yield _sse_event("step", {
                "step": "enriching_company",
                "message": "Enriching company data from Apollo..."
            })

            try:
                enriched = await company_manager.get_intel(user_id, company_id)
                company = enriched  # Update local reference
                yield _sse_event("step", {
                    "step": "company_enriched",
                    "message": "Company data enriched"
                })
            except Exception as e:
                app_logger.warning(f"Company enrichment failed for {company_id}: {e}")
                yield _sse_event("step", {
                    "step": "enrichment_skipped",
                    "message": "Could not enrich company, continuing..."
                })

        # =====================================================================
        # Step 2: Track company if not already tracked
        # =====================================================================
        tracking = await pipeline_manager.get_company_tracking_status(user_id, company_id)

        if not tracking:
            yield _sse_event("step", {
                "step": "tracking_company",
                "message": "Adding company to your pipeline..."
            })

            await pipeline_manager.track_company(user_id, company_id, status="researching")

            yield _sse_event("step", {
                "step": "company_tracked",
                "message": "Company added to pipeline"
            })

        # =====================================================================
        # Step 3: Discover jobs (with 1-day freshness)
        # =====================================================================
        yield _sse_event("step", {
            "step": "discovering_jobs",
            "message": "Finding jobs at this company..."
        })

        jobs_result = await company_manager.find_jobs(
            user_id, company_id,
            freshness_days=JOBS_FRESHNESS_DAYS,
            wait_for_completion=True,
        )

        yield _sse_event("step", {
            "step": "jobs_discovered",
            "message": f"Found {jobs_result['count']} jobs",
            "count": jobs_result["count"],
            "discovery_status": jobs_result["discovery_status"]
        })

        # =====================================================================
        # Step 4: Discover contacts (with 7-day freshness)
        # =====================================================================
        yield _sse_event("step", {
            "step": "discovering_contacts",
            "message": "Finding contacts at this company..."
        })

        contacts_result = await company_manager.find_contacts(
            user_id, company_id, freshness_days=CONTACTS_FRESHNESS_DAYS
        )

        yield _sse_event("step", {
            "step": "contacts_discovered",
            "message": f"Found {contacts_result['count']} contacts",
            "count": contacts_result["count"],
            "discovery_status": contacts_result["discovery_status"]
        })

        # =====================================================================
        # Step 5: Run matching agents in parallel
        # =====================================================================
        yield _sse_event("step", {
            "step": "matching",
            "message": "Analyzing jobs and contacts for best matches..."
        })

        # Create tasks for both agents
        job_task = asyncio.create_task(
            _collect_events(run_job_discovery(company_id), "job")
        )
        contact_task = asyncio.create_task(
            _collect_events(run_contact_discovery(company_id), "contact")
        )

        # Wait for both to complete
        job_events, contact_events = await asyncio.gather(job_task, contact_task)

        # Stream job matches
        for event in job_events:
            if event["event"] == "job_match":
                yield _sse_event("job_match", event["data"])

        # Stream contact matches
        for event in contact_events:
            if event["event"] == "contact_match":
                yield _sse_event("contact_match", event["data"])

        # Signal completion
        job_count = len([e for e in job_events if e["event"] == "job_match"])
        contact_count = len([e for e in contact_events if e["event"] == "contact_match"])

        # Update last_hunted_at timestamp
        await pipeline_manager.update_last_hunted_at(user_id, company_id)

        yield _sse_event("hunt_complete", {
            "company_id": company_id,
            "job_count": job_count,
            "contact_count": contact_count
        })

    except Exception as e:
        app_logger.error(f"Hunt event generator error: {e}", exc_info=True)
        yield _sse_event("error", {"error": "Hunt failed"})

    finally:
        # Always clear the hunt in progress flag
        try:
            await pipeline_manager.set_hunt_in_progress(user_id, company_id, False)
        except Exception as cleanup_error:
            app_logger.error(f"Failed to clear hunt in progress flag: {cleanup_error}")


async def _collect_events(generator, agent_type: str):
    """Collect all events from an async generator into a list."""
    events = []
    try:
        async for event in generator:
            events.append(event)
    except Exception as e:
        app_logger.error(f"{agent_type} discovery error: {e}")
        events.append({"event": "error", "data": {"error": str(e)}})
    return events


# =============================================================================
# Endpoints
# =============================================================================


@router.post("/{company_id}")
@handle_exceptions()
async def start_hunt(
    company_id: str,
    user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Start a hunt for a company.

    Validates the company exists and user can access it.
    Returns immediately - subscribe to GET /{company_id}/events for results.

    Args:
        company_id: Company UUID

    Returns:
        {"status": "started", "company_id": "..."}
    """
    from melting.core.company import company_manager
    from melting.core.pipeline_manager import pipeline_manager

    # Validate company exists
    company = await company_manager.get(company_id)
    if not company:
        raise ResourceNotFoundException("Company not found")

    # Check if hunt is already in progress for this company
    if await pipeline_manager.is_hunt_in_progress(user.user_id, company_id):
        raise ValidationException(
            "A hunt is already in progress for this company. Please wait for it to complete."
        )

    app_logger.info(f"Hunt started for company {company_id} by user {user.user_id}")

    return {
        "status": "started",
        "company_id": company_id,
        "company_name": company["name"],
    }


@router.get("/{company_id}/events")
async def hunt_events(
    company_id: str,
    user: RequestContext = Depends(get_current_user),
) -> StreamingResponse:
    """
    SSE stream for hunt results.

    Subscribe to this endpoint after calling POST to start hunt.
    Events are streamed as job and contact matches are found.

    SSE Events:
    - hunt_started: Hunt has begun
    - job_match: A matched job was found {job_id, reason}
    - contact_match: A recommended contact was found {contact_id, reason}
    - hunt_complete: Hunt finished {company_id, job_count, contact_count}
    - error: An error occurred {error}

    Args:
        company_id: Company UUID

    Returns:
        StreamingResponse with SSE events
    """
    from melting.core.company import company_manager

    # Validate company exists
    company = await company_manager.get(company_id)
    if not company:
        raise ResourceNotFoundException("Company not found")

    return StreamingResponse(
        hunt_event_generator(user.user_id, company_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )
