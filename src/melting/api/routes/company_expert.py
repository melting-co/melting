"""API routes for Company Expert Agent"""
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/agents/company", tags=["company-expert"])


# =============================================================================
# Request/Response Models
# =============================================================================

class CompanyExpertPromptRequest(BaseModel):
    """Request model for agent prompt"""
    prompt: str
    conversation_id: Optional[str] = None
    company_id: Optional[str] = None


class ConversationCreateRequest(BaseModel):
    """Request model for creating a conversation"""
    company_id: Optional[str] = None
    title: Optional[str] = None


# =============================================================================
# SSE Generator
# =============================================================================

async def sse_generator(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None,
    company_context: Optional[Dict[str, Any]] = None
):
    """
    Generate SSE events from agent execution.

    Yields SSE-formatted events:
    - event: token / tool_calls / tool_result / complete / error
    - data: JSON payload
    """
    from melting.agents.company_expert_agent import execute_company_expert_prompt

    try:
        async for event in execute_company_expert_prompt(
            prompt=prompt,
            user_id=user_id,
            conversation_id=conversation_id,
            company_context=company_context
        ):
            event_type = event.get("event", "message")
            event_data = event.get("data", {})

            yield f"event: {event_type}\n"
            yield f"data: {json.dumps(event_data)}\n\n"

    except Exception as e:
        app_logger.error(f"SSE generator error: {e}", exc_info=True)
        yield f"event: error\n"
        yield f"data: {json.dumps({'error': 'Agent execution failed'})}\n\n"


# =============================================================================
# Endpoints
# =============================================================================

@router.post("/prompt")
async def company_expert_prompt(
    request: CompanyExpertPromptRequest,
    user: RequestContext = Depends(get_current_user)
) -> StreamingResponse:
    """
    Execute a prompt with the Company Expert Agent.

    Returns Server-Sent Events (SSE) stream with:
    - token: Streaming text tokens
    - tool_calls: When agent calls a tool
    - tool_result: Tool execution result
    - complete: Final response with conversation_id
    - error: Error information
    """
    from melting.core.companies.company_manager import company_manager
    from melting.core.dao import user_relations_dao

    user_id = user.user_id

    # Load company context if company_id provided
    company_context = None
    if request.company_id:
        # Verify company exists
        company = await company_manager.get_company(request.company_id)

        # Check if user has this company tracked, auto-add if not
        user_company = await user_relations_dao.get_company_tracking(user_id, request.company_id)
        if not user_company:
            await user_relations_dao.track_company(user_id, request.company_id, status="researching")

        company_context = company

    return StreamingResponse(
        sse_generator(
            prompt=request.prompt,
            user_id=user_id,
            conversation_id=request.conversation_id,
            company_context=company_context
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@handle_exceptions()
@router.post("/conversations/create")
async def create_conversation(
    request: ConversationCreateRequest,
    user: RequestContext = Depends(get_current_user)
) -> StreamingResponse:
    """Create conversation and stream welcome message"""
    from melting.agents.company_expert_agent import generate_welcome_message_sse
    from melting.agents.conversation_manager import company_expert_conversation_manager

    user_id = user.user_id

    # Create conversation first (errors here caught by @handle_exceptions)
    conversation_id = await company_expert_conversation_manager.get_or_create_conversation(
        user_id=user_id,
        company_id=request.company_id,
        title=request.title
    )

    # Load company context if provided
    company_context = None
    if request.company_id:
        from melting.core.companies.company_manager import company_manager
        company_context = await company_manager.get_company(request.company_id)

    # Return SSE stream with welcome (errors inside generator yield error events)
    async def welcome_sse_wrapper():
        async for event in generate_welcome_message_sse(
            conversation_id=conversation_id,
            user_id=user_id,
            company_context=company_context
        ):
            event_type = event.get("event", "message")
            event_data = event.get("data", {})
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
    """Get conversation with messages"""
    from melting.agents.conversation_manager import company_expert_conversation_manager

    user_id = user.user_id

    # Get conversation metadata via manager
    conversation = await company_expert_conversation_manager.get_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    if not conversation:
        raise ValidationException("Conversation not found")

    # Get messages via manager
    messages = await company_expert_conversation_manager.load_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    return {
        "status": "success",
        "conversation": {
            "id": conversation["id"],
            "agent_type": conversation["agent_type"],
            "company_id": str(conversation["company_id"]) if conversation.get("company_id") else None,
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
    from melting.agents.conversation_manager import company_expert_conversation_manager

    user_id = user.user_id

    # Delete via manager
    deleted = await company_expert_conversation_manager.delete_conversation(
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
@router.get("/health")
async def agent_health() -> Dict[str, Any]:
    """Health check for the agent service"""
    import os

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))

    return {
        "status": "success",
        "agent": "company_expert",
        "openai_configured": has_openai_key
    }
