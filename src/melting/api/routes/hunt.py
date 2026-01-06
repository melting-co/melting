"""API routes for Hunt feature - Job and Contact Discovery"""
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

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
# Request Models
# =============================================================================


class HuntChatRequest(BaseModel):
    """Request model for hunt follow-up chat."""
    prompt: str
    conversation_id: Optional[str] = None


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
    5. Run Hunt Agent to find matching jobs and contacts

    Yields SSE-formatted events:
    - hunt_started: Hunt has begun
    - step: Progress update for orchestration steps
    - job_match: A matched job was found
    - contact_match: A recommended contact was found
    - hunt_complete: Hunt finished
    - error: An error occurred
    """
    from melting.agents.hunt_agent import run_hunt_agent
    from melting.core.company import company_manager
    from melting.core.company_lifecycle_manager import company_lifecycle_manager
    from melting.core.hunt_manager import hunt_manager

    job_count = 0
    contact_count = 0

    try:
        # Mark hunt as in progress
        await hunt_manager.set_hunt_in_progress(user_id, company_id, True)

        # Signal hunt started
        yield _sse_event("hunt_started", {"company_id": company_id})

        # =====================================================================
        # Step 1: Enrich company if needed
        # =====================================================================
        company = await company_manager.get(company_id)

        if not company.get("apollo_organization_id"):  # noqa: ignore principle linter - nullable field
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
        tracking = await company_lifecycle_manager.get_company_tracking_status(user_id, company_id)

        if not tracking:
            yield _sse_event("step", {
                "step": "tracking_company",
                "message": "Adding company to your pipeline..."
            })

            await company_lifecycle_manager.track_company(user_id, company_id, status="researching")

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
        # Step 5: Run Hunt Agent to find matching jobs and contacts
        # =====================================================================
        yield _sse_event("step", {
            "step": "matching",
            "message": "Analyzing jobs and contacts for best matches..."
        })

        # Create empty hunt_results row (will be populated by agent tools)
        await hunt_manager.save_results(
            user_id, company_id,
            job_matches=[],
            contact_matches=[]
        )

        # Run the hunt agent and stream results
        async for event in run_hunt_agent(user_id, company_id):
            if event["event"] == "job_match":
                job_count += 1
                yield _sse_event("job_match", event["data"])
            elif event["event"] == "contact_match":
                contact_count += 1
                yield _sse_event("contact_match", event["data"])
            elif event["event"] == "error":
                yield _sse_event("error", event["data"])

        # Update last_hunted_at timestamp
        await hunt_manager.update_last_hunted_at(user_id, company_id)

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
            await hunt_manager.set_hunt_in_progress(user_id, company_id, False)
        except Exception as cleanup_error:
            app_logger.error(f"Failed to clear hunt in progress flag: {cleanup_error}")


async def hunt_chat_event_generator(
    user_id: str,
    company_id: str,
    prompt: str,
):
    """
    Generate SSE events for hunt follow-up chat.

    Args:
        user_id: User UUID
        company_id: Company UUID
        prompt: User's follow-up prompt

    Yields:
        SSE-formatted events for new matches and agent messages
    """
    from melting.agents.hunt_agent import run_hunt_agent

    try:
        async for event in run_hunt_agent(
            user_id, company_id,
            prompt=prompt,
            is_follow_up=True
        ):
            if event["event"] == "job_match":
                yield _sse_event("job_match", event["data"])
            elif event["event"] == "contact_match":
                yield _sse_event("contact_match", event["data"])
            elif event["event"] == "message":
                yield _sse_event("message", event["data"])
            elif event["event"] == "complete":
                yield _sse_event("complete", event["data"])
            elif event["event"] == "error":
                yield _sse_event("error", event["data"])

    except Exception as e:
        app_logger.error(f"Hunt chat error: {e}", exc_info=True)
        yield _sse_event("error", {"error": "Chat failed"})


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
    from melting.core.hunt_manager import hunt_manager

    # Validate company exists
    company = await company_manager.get(company_id)
    if not company:
        raise ResourceNotFoundException("Company not found")

    # Check if hunt is already in progress for this company
    if await hunt_manager.is_hunt_in_progress(user.user_id, company_id):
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
    - step: Progress update {step, message}
    - job_match: A matched job {job_id, title, reason}
    - contact_match: A recommended contact {contact_id, name, title, reason}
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


@router.get("/{company_id}/results")
@handle_exceptions()
async def get_hunt_results(
    company_id: str,
    user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get persisted hunt results for a company.

    Use this to restore results after page refresh.

    Args:
        company_id: Company UUID

    Returns:
        {"status": "success", "data": {...}} or {"status": "success", "data": null}
    """
    from melting.core.hunt_manager import hunt_manager

    result = await hunt_manager.get_results(user.user_id, company_id)

    if not result:
        return {
            "status": "success",
            "data": None
        }

    return {
        "status": "success",
        "data": {
            "job_matches": result["job_matches"],
            "contact_matches": result["contact_matches"],
            "conversation_id": result["conversation_id"],
            "updated_at": result["updated_at"],  # Already ISO string from row_to_dict
        }
    }


@router.post("/{company_id}/chat")
@handle_exceptions()
async def start_hunt_chat(
    company_id: str,
    request: HuntChatRequest,
    user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Start a follow-up hunt chat.

    Creates a new conversation if conversation_id not provided.
    Links conversation to hunt_results for context.

    Args:
        company_id: Company UUID
        request: Chat request with prompt and optional conversation_id

    Returns:
        {"status": "started", "conversation_id": "..."}
    """
    from melting.agents.conversation_manager import ConversationManager
    from melting.core.hunt_manager import hunt_manager

    # Get or create conversation using ConversationManager
    conversation_manager = ConversationManager(agent_type="hunt")

    if request.conversation_id:
        conversation_id = request.conversation_id
    else:
        conversation_id, _ = await conversation_manager.get_or_create_conversation(
            user_id=user.user_id,
            company_id=company_id,
            force_new=True,
        )
        # Link conversation to hunt results
        await hunt_manager.set_conversation_id(
            user.user_id, company_id, conversation_id
        )

    return {
        "status": "started",
        "conversation_id": conversation_id,
    }


@router.get("/{company_id}/chat/events")
async def hunt_chat_events(
    company_id: str,
    prompt: str,
    user: RequestContext = Depends(get_current_user),
) -> StreamingResponse:
    """
    SSE stream for hunt chat follow-up.

    Subscribe after calling POST /chat to get the conversation ID.

    SSE Events:
    - job_match: A new matched job {job_id, title, reason}
    - contact_match: A new matched contact {contact_id, name, title, reason}
    - message: Agent response text {content}
    - complete: Chat finished
    - error: An error occurred {error}

    Args:
        company_id: Company UUID
        prompt: The follow-up prompt

    Returns:
        StreamingResponse with SSE events
    """
    return StreamingResponse(
        hunt_chat_event_generator(user.user_id, company_id, prompt),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
