"""API routes for Profile Agent"""
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.security.llm_sanitizer import sanitize_agent_message

router = APIRouter(prefix="/api/agents/profile", tags=["profile-agent"])


# =============================================================================
# Request/Response Models
# =============================================================================


class ProfileAgentPromptRequest(BaseModel):
    """Request model for agent prompt"""
    prompt: str
    conversation_id: Optional[str] = None


class ConversationCreateRequest(BaseModel):
    """Request model for creating a conversation"""
    title: Optional[str] = None
    force_new: bool = False


class UpdateTitleRequest(BaseModel):
    """Request model for updating conversation title"""
    title: str = Field(..., min_length=1, max_length=200)


# =============================================================================
# SSE Generator
# =============================================================================


async def sse_generator(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None
):
    """
    Generate SSE events from agent execution.

    Yields SSE-formatted events:
    - event: token / tool_calls / tool_result / complete / error
    - data: JSON payload
    """
    from melting.agents.profile_agent import execute_profile_agent_prompt

    try:
        async for event in execute_profile_agent_prompt(
            prompt=prompt,
            user_id=user_id,
            conversation_id=conversation_id
        ):
            event_type = event.get("event", "message")  # noqa: ignore principle linter  # SSE streaming
            event_data = event.get("data", {})  # noqa: ignore principle linter  # SSE streaming

            yield f"event: {event_type}\n"
            yield f"data: {json.dumps(event_data)}\n\n"

    except Exception as e:
        app_logger.error(f"SSE generator error: {e}", exc_info=True)
        yield "event: error\n"
        yield f"data: {json.dumps({'error': 'Agent execution failed'})}\n\n"


# =============================================================================
# Endpoints
# =============================================================================


@router.post("/prompt")
async def profile_agent_prompt(
    request: ProfileAgentPromptRequest,
    user: RequestContext = Depends(get_current_user)
) -> StreamingResponse:
    """
    Execute a prompt with the Profile Agent.

    Returns Server-Sent Events (SSE) stream with:
    - token: Streaming text tokens
    - tool_calls: When agent calls a tool
    - tool_result: Tool execution result
    - complete: Final response with conversation_id
    - error: Error information
    """
    user_id = user.user_id

    # Sanitize user input before it reaches the agent
    sanitized_prompt = sanitize_agent_message(request.prompt)

    return StreamingResponse(
        sse_generator(
            prompt=sanitized_prompt,
            user_id=user_id,
            conversation_id=request.conversation_id
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@handle_exceptions()
@router.get("/conversations")
async def list_conversations(
    limit: int = Query(20, ge=1, le=100, description="Max conversations to return"),
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """List profile agent conversations for current user"""
    from melting.agents.profile_agent import profile_agent_conversation_manager

    conversations = await profile_agent_conversation_manager.list_conversations(
        user_id=user.user_id,
        company_id=None,
        limit=limit
    )

    return {
        "status": "success",
        "conversations": [
            {
                "id": conv["id"],
                "title": conv.get("title"),
                "message_count": conv.get("message_count", 0),  # noqa: ignore principle linter  # aggregation count
                "created_at": conv["created_at"].isoformat() if conv.get("created_at") else None,
                "updated_at": conv["updated_at"].isoformat() if conv.get("updated_at") else None
            }
            for conv in conversations
        ]
    }


@handle_exceptions()
@router.post("/conversations/create")
async def create_conversation(
    request: ConversationCreateRequest,
    user: RequestContext = Depends(get_current_user)
):
    """Create conversation and optionally stream welcome message.

    Returns:
        - If new conversation: StreamingResponse with welcome message
        - If existing conversation resumed: JSON with conversation_id
    """
    from melting.agents.profile_agent import (
        generate_welcome_message_sse,
        profile_agent_conversation_manager,
    )

    user_id = user.user_id

    # Create conversation first (errors here caught by @handle_exceptions)
    conversation_id, is_new = await profile_agent_conversation_manager.get_or_create_conversation(
        user_id=user_id,
        company_id=None,
        title=request.title,
        force_new=request.force_new
    )

    # If resuming existing conversation, just return the ID (no welcome)
    if not is_new:
        return {
            "status": "success",
            "data": {
                "conversation_id": conversation_id,
                "is_new": False
            }
        }

    # Return SSE stream with welcome (errors inside generator yield error events)
    async def welcome_sse_wrapper():
        async for event in generate_welcome_message_sse(
            conversation_id=conversation_id,
            user_id=user_id
        ):
            event_type = event.get("event", "message")  # noqa: ignore principle linter  # SSE streaming
            event_data = event.get("data", {})  # noqa: ignore principle linter  # SSE streaming
            yield f"event: {event_type}\n"
            yield f"data: {json.dumps(event_data)}\n\n"

    return StreamingResponse(
        welcome_sse_wrapper(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@handle_exceptions()
@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Fetch conversation metadata and full message history for display in UI."""
    from melting.agents.profile_agent import profile_agent_conversation_manager

    user_id = user.user_id

    # Get conversation metadata via manager
    conversation = await profile_agent_conversation_manager.get_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    if not conversation:
        raise ValidationException("Conversation not found")

    # Get messages via manager
    messages = await profile_agent_conversation_manager.load_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    return {
        "status": "success",
        "conversation": {
            "id": conversation["id"],
            "agent_type": conversation["agent_type"],
            "title": conversation.get("title"),
            "created_at": conversation["created_at"].isoformat() if conversation.get("created_at") else None,
            "updated_at": conversation["updated_at"].isoformat() if conversation.get("updated_at") else None
        },
        "messages": [
            {
                "role": msg.role.value,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat() if msg.timestamp else None,
                "tool_calls": msg.tool_calls,
                "tool_call_id": msg.tool_call_id
            }
            for msg in messages
        ]
    }


@handle_exceptions()
@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Delete a conversation and all its messages"""
    from melting.agents.profile_agent import profile_agent_conversation_manager

    user_id = user.user_id

    # Delete via manager
    deleted = await profile_agent_conversation_manager.delete_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    if not deleted:
        raise ValidationException("Conversation not found")

    return {
        "status": "success",
        "message": "Conversation deleted"
    }


@handle_exceptions()
@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: str,
    request: UpdateTitleRequest,
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Rename a conversation - used when user edits the title in the sidebar."""
    from melting.agents.profile_agent import profile_agent_conversation_manager

    user_id = user.user_id

    updated = await profile_agent_conversation_manager.update_title(
        conversation_id=conversation_id,
        user_id=user_id,
        title=request.title
    )

    if not updated:
        raise ValidationException("Conversation not found")

    return {
        "status": "success",
        "message": "Conversation updated"
    }


@handle_exceptions()
@router.post("/conversations/{conversation_id}/cancel")
async def cancel_conversation(
    conversation_id: str,
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Cancel an ongoing agent execution"""
    from melting.agents.agent_prompt import get_session_cache

    session_cache = get_session_cache()
    await session_cache.cancel("profile_agent", conversation_id)

    app_logger.info(f"Cancellation requested for profile_agent conversation {conversation_id}")

    return {
        "status": "success",
        "message": f"Cancellation requested for conversation {conversation_id}"
    }


@handle_exceptions()
@router.get("/health")
async def agent_health() -> Dict[str, Any]:
    """Health check for the agent service"""
    import os

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))

    return {
        "status": "success",
        "agent": "profile_agent",
        "openai_configured": has_openai_key
    }
