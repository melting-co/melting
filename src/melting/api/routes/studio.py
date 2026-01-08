"""API routes for Personalization Studio.

The studio provides an interface for crafting personalized outreach emails
with AI assistance. Sessions track the composition workflow.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.studio.session_manager import session_manager

router = APIRouter(prefix="/api/studio", tags=["studio"])


# =============================================================================
# Request Models
# =============================================================================


class CreateSessionRequest(BaseModel):
    """Request to create a studio session."""

    contact_id: str
    company_id: str
    job_id: Optional[str] = None


class ChatRequest(BaseModel):
    """Request to chat with the messaging agent."""

    message: str


class DraftLink(BaseModel):
    """Link to include in email."""

    url: str
    label: str


class SaveDraftRequest(BaseModel):
    """Request to manually save/edit a draft."""

    subject: str
    body: str
    include_resume: bool = False
    links: Optional[List[DraftLink]] = None


# =============================================================================
# Session Management
# =============================================================================


@router.post("/sessions")
@handle_exceptions()
async def create_session(
    request: CreateSessionRequest,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Create a studio session for composing an email to a contact.

    If an existing draft exists for this contact, it will be loaded into the session.

    The session tracks:
    - Target contact, company, and optional job
    - Current draft (subject + body)
    - Conversation history for multi-turn refinement
    """
    from melting.core.company import company_manager
    from melting.core.outreach.message_manager import message_manager

    user_id = user.user_id

    # Validate contact and company exist
    await company_manager.get(request.company_id)
    await company_manager.get_contact(request.contact_id)
    if request.job_id:
        await company_manager.get_job(request.job_id)

    # Create session
    session = await session_manager.create_session(
        user_id=user_id,
        contact_id=request.contact_id,
        company_id=request.company_id,
        job_id=request.job_id,
    )

    # Check for existing draft - first from messages table, then from sequence enrollment
    existing_draft = await message_manager.get_draft_for_contact(
        user_id=user_id,
        company_id=request.company_id,
        contact_id=request.contact_id,
    )

    has_existing_draft = False

    if existing_draft:
        attachments = existing_draft.get("attachments") or {}
        session.update_draft(
            subject=existing_draft.get("subject") or "",
            body=existing_draft.get("body_text") or "",
            include_resume=bool(attachments.get("resume")),
            links=attachments.get("links"),
        )
        has_existing_draft = True
    else:
        # Check for sequence enrollment draft
        from melting.core.outreach.sequence_manager import sequence_manager
        enrollment_draft = await sequence_manager.get_enrollment_draft_for_contact(
            user_id=user_id,
            company_id=request.company_id,
            contact_id=request.contact_id,
        )
        if enrollment_draft:
            session.update_draft(
                subject=enrollment_draft.get("subject") or "",
                body=enrollment_draft.get("body") or "",
                include_resume=False,
                links=None,
            )
            has_existing_draft = True

    response = session.to_dict()
    response["has_existing_draft"] = has_existing_draft
    return response


@router.get("/sessions/{session_id}")
@handle_exceptions()
async def get_session(
    session_id: str,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """Returns session state including draft, hooks used, and message count."""
    session = await session_manager.get_session(session_id, user.user_id)
    if not session:
        raise ValidationException("Session not found or expired")

    return session.to_dict()


@router.delete("/sessions/{session_id}")
@handle_exceptions()
async def delete_session(
    session_id: str,
    user=Depends(get_current_user),
) -> Dict[str, str]:
    """Delete a session."""
    deleted = await session_manager.delete_session(session_id, user.user_id)
    if not deleted:
        raise ValidationException("Session not found")
    return {"status": "success"}


# =============================================================================
# Agent Interaction
# =============================================================================


@router.post("/sessions/{session_id}/generate")
@handle_exceptions()
async def generate_email(
    session_id: str,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Generate an initial email draft using the messaging agent.

    The agent will fetch context (user profile, contact info, company info,
    news, research) via tools and generate a personalized email.
    """
    from melting.agents.messaging_agent import generate_email as agent_generate

    user_id = user.user_id

    session = await session_manager.get_session(session_id, user_id)
    if not session:
        raise ValidationException("Session not found")

    # Generate email
    result = await agent_generate(
        user_id=user_id,
        contact_id=session.contact_id,
        company_id=session.company_id,
        job_id=session.job_id,
    )

    # Debug: Log what the agent returned
    from melting.core.infrastructure.logging import app_logger
    app_logger.info(
        f"[STUDIO] Agent result - subject: {result.get('subject')}, "
        f"body_len: {len(result.get('body') or '')}, hooks: {result.get('hooks_used')}"
    )

    if result.get("error"):
        raise ValidationException(result["error"])

    # Update session with draft
    if result["subject"] and result["body"]:
        session.update_draft(
            subject=result["subject"],
            body=result["body"],
            hooks_used=result["hooks_used"],
            include_resume=result["include_resume"],
            links=result["links"],
        )

    return {
        "draft": session.draft,
        "hooks_used": session.hooks_used,
        "explanation": result["explanation"],
    }


@router.post("/sessions/{session_id}/chat")
@handle_exceptions()
async def chat_with_agent(
    session_id: str,
    request: ChatRequest,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Send a message to refine the current draft.

    Use this for requests like:
    - "Make it shorter"
    - "Add a reference to their recent funding"
    - "Change the subject line"
    """
    from melting.agents.messaging_agent import refine_email

    user_id = user.user_id

    session = await session_manager.get_session(session_id, user_id)
    if not session:
        raise ValidationException("Session not found")

    if not session.draft:
        raise ValidationException("No draft to refine. Call /generate first.")

    # Add user message to history
    session.add_user_message(request.message)

    # Refine email
    result = await refine_email(
        user_id=user_id,
        contact_id=session.contact_id,
        company_id=session.company_id,
        instruction=request.message,
        current_draft=session.draft,
        job_id=session.job_id,
        conversation_history=session.conversation_history[:-1],  # Exclude the message we just added
    )

    if result.get("error"):
        raise ValidationException(result["error"])

    # Update session with refined draft
    if result["subject"] and result["body"]:
        session.update_draft(
            subject=result["subject"],
            body=result["body"],
            hooks_used=result["hooks_used"],
            include_resume=result["include_resume"],
            links=result["links"],
        )

    # Add assistant response to history
    if result["explanation"]:
        session.add_assistant_message(result["explanation"])

    return {
        "draft": session.draft,
        "hooks_used": session.hooks_used,
        "explanation": result["explanation"],
    }


@router.post("/sessions/{session_id}/chat/stream")
async def chat_with_agent_stream(
    session_id: str,
    request: ChatRequest,
    user=Depends(get_current_user),
) -> StreamingResponse:
    """
    Stream a refinement response from the messaging agent.

    Returns SSE events:
    - {"event": "started", "data": {}}
    - {"event": "draft", "data": {"subject": "...", "body": "...", ...}}
    - {"event": "message", "data": {"content": "..."}}
    - {"event": "complete", "data": {}}
    - {"event": "error", "data": {"error": "..."}}
    """
    import json

    from melting.agents.messaging_agent import run_messaging_agent

    user_id = user.user_id

    session = await session_manager.get_session(session_id, user_id)
    if not session:
        raise ValidationException("Session not found")

    if not session.draft:
        raise ValidationException("No draft to refine. Call /generate first.")

    # Add user message to history
    session.add_user_message(request.message)

    async def event_generator():
        explanation_parts = []

        async for event in run_messaging_agent(
            user_id=user_id,
            contact_id=session.contact_id,
            company_id=session.company_id,
            message=request.message,
            job_id=session.job_id,
            current_draft=session.draft,
            conversation_history=session.conversation_history[:-1],
        ):
            # Update session state on draft event
            if event["event"] == "draft":
                data = event["data"]
                session.update_draft(
                    subject=data["subject"],
                    body=data["body"],
                    hooks_used=data["hooks_used"],
                    include_resume=data["include_resume"],
                    links=data["links"],
                )

            # Collect explanation
            if event["event"] == "message":
                explanation_parts.append(event["data"]["content"])

            # Add assistant message on complete
            if event["event"] == "complete" and explanation_parts:
                session.add_assistant_message("".join(explanation_parts))

            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )


# =============================================================================
# Draft Management
# =============================================================================


@router.put("/sessions/{session_id}/draft")
@handle_exceptions()
async def save_draft(
    session_id: str,
    request: SaveDraftRequest,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """Manually save/edit the draft and persist to database."""
    from melting.core.outreach.message_manager import message_manager

    session = await session_manager.get_session(session_id, user.user_id)
    if not session:
        raise ValidationException("Session not found")

    # Convert links to list of dicts for storage
    links_data = [{"url": link.url, "label": link.label} for link in request.links] if request.links else None

    # Update in-memory session
    session.update_draft(
        subject=request.subject,
        body=request.body,
        include_resume=request.include_resume,
        links=links_data,
    )

    # Persist to database (upserts - overwrites existing draft)
    result = await message_manager.create_draft(
        user_id=user.user_id,
        company_id=session.company_id,
        contact_id=session.contact_id,
        subject=request.subject,
        body=request.body,
        include_resume=request.include_resume,
        links=links_data,
    )

    return {
        "status": "success",
        "draft_id": result["draft"]["id"],
        "action": result["action"],
    }


@router.post("/sessions/{session_id}/send")
@handle_exceptions()
async def send_email(
    session_id: str,
    user=Depends(get_current_user),
) -> Dict[str, Any]:
    """Send the composed email via Gmail."""
    from melting.core.outreach.message_manager import message_manager

    user_id = user.user_id

    session = await session_manager.get_session(session_id, user_id)
    if not session:
        raise ValidationException("Session not found")

    if not session.draft:
        raise ValidationException("No draft to send")

    # Look up the persisted draft to get its ID (for attachment processing)
    existing_draft = await message_manager.get_draft_for_contact(
        user_id=user_id,
        company_id=session.company_id,
        contact_id=session.contact_id,
    )
    draft_id = existing_draft["id"] if existing_draft else None

    # Send via message_manager (passing draft_id enables attachment processing)
    result = await message_manager.send_message(
        user_id=user_id,
        contact_id=session.contact_id,
        subject=session.draft["subject"],
        body=session.draft["body"],
        company_id=session.company_id,
        draft_id=draft_id,
    )

    return {
        "status": "sent",
        "message_id": str(result.id),
        "to": result.to_email,
    }
