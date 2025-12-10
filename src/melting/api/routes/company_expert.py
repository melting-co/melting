"""API routes for Company Expert Agent"""
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.response_handler import handle_exceptions
from melting.core.security.llm_sanitizer import sanitize_agent_message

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
    force_new: bool = False  # If True, always create new (don't resume existing)


class ApprovalResponseRequest(BaseModel):
    """Request model for approval responses (human-in-the-loop)"""
    conversation_id: str = Field(..., description="The conversation ID that was interrupted")
    interrupt_id: str = Field(..., description="The interrupt ID from the approval request")
    approved: bool = Field(..., description="Whether the user approved the tool execution")
    user_comment: Optional[str] = Field(None, description="Optional comment from the user")


# =============================================================================
# SSE Generator
# =============================================================================

async def sse_generator(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None,
    company_id: Optional[str] = None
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
            company_id=company_id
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
    from melting.core.companies.company_pipeline_manager import company_pipeline_manager

    user_id = user.user_id

    # Sanitize user input before it reaches the agent
    sanitized_prompt = sanitize_agent_message(request.prompt)

    # Validate company and auto-track if provided
    if request.company_id:
        # Verify company exists (raises if not found)
        await company_manager.get_company(request.company_id)

        # Check if user has this company tracked, auto-add if not
        user_company = await company_pipeline_manager.get_company_tracking_status(user_id, request.company_id)
        if not user_company:
            await company_pipeline_manager.track_company(user_id, request.company_id, status="researching")

    return StreamingResponse(
        sse_generator(
            prompt=sanitized_prompt,
            user_id=user_id,
            conversation_id=request.conversation_id,
            company_id=request.company_id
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
    company_id: Optional[str] = Query(None, description="Filter by company ID"),
    limit: int = Query(20, ge=1, le=100, description="Max conversations to return"),
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """List conversations for current user, optionally filtered by company"""
    from melting.agents.conversation_manager import company_expert_conversation_manager

    conversations = await company_expert_conversation_manager.list_conversations(
        user_id=user.user_id,
        company_id=company_id,
        limit=limit
    )

    return {
        "status": "success",
        "conversations": [
            {
                "id": conv["id"],
                "title": conv.get("title"),
                "company_id": str(conv["company_id"]) if conv.get("company_id") else None,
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
    from melting.agents.company_expert_agent import generate_welcome_message_sse
    from melting.agents.conversation_manager import company_expert_conversation_manager

    user_id = user.user_id

    # Create conversation first (errors here caught by @handle_exceptions)
    conversation_id, is_new = await company_expert_conversation_manager.get_or_create_conversation(
        user_id=user_id,
        company_id=request.company_id,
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


class UpdateTitleRequest(BaseModel):
    """Request model for updating conversation title"""
    title: str = Field(..., min_length=1, max_length=200)


@handle_exceptions()
@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: str,
    request: UpdateTitleRequest,
    user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """Update conversation title"""
    from melting.agents.conversation_manager import company_expert_conversation_manager

    user_id = user.user_id

    updated = await company_expert_conversation_manager.update_title(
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
    await session_cache.cancel("company_expert", conversation_id)

    app_logger.info(f"Cancellation requested for company_expert conversation {conversation_id}")

    return {
        "status": "success",
        "message": f"Cancellation requested for conversation {conversation_id}"
    }


@router.post("/approval-response")
async def approval_response(
    request: ApprovalResponseRequest,
    user: RequestContext = Depends(get_current_user)
) -> StreamingResponse:
    """
    Handle user approval/rejection of a tool execution and resume the agent.

    This endpoint is called when the user responds to an approval request
    (e.g., for enrich_contacts which costs Apollo credits).

    Returns SSE stream as the agent continues execution.
    """
    from langgraph.types import Command

    from melting.agents.agent_prompt import execute_agent_prompt
    from melting.agents.company_expert_agent import create_company_expert_graph
    from melting.agents.company_expert_tools import get_company_expert_tools
    from melting.agents.conversation_manager import company_expert_conversation_manager
    from melting.agents.tool_approval import get_tool_approval_guard

    app_logger.info(
        f"[Approval Response] Received for conversation {request.conversation_id}: "
        f"interrupt_id={request.interrupt_id}, approved={request.approved}"
    )

    # Sanitize optional user comment before it reaches the agent
    sanitized_comment = None
    if request.user_comment:
        sanitized_comment = sanitize_agent_message(request.user_comment)

    # Resolve the approval using the approval guard
    approval_guard = get_tool_approval_guard()

    approval_result = approval_guard.resolve_approval(
        interrupt_id=request.interrupt_id,
        approved=request.approved,
        user_comment=sanitized_comment
    )

    app_logger.info(f"[Approval Response] Resolved: {approval_result}")

    user_id = user.user_id

    # Create SSE generator that resumes the graph
    async def resume_sse_generator():
        # First emit the approval decision event
        approval_event = {
            "event": "approval_decision",
            "data": {
                "approved": request.approved,
                "tool_name": approval_result.get("tool_name"),
                "interrupt_id": request.interrupt_id,
            }
        }
        yield f"event: {approval_event['event']}\n"
        yield f"data: {json.dumps(approval_event['data'])}\n\n"

        try:
            # Get tools
            tools = get_company_expert_tools()

            # Create graph factory
            def create_graph(tools_param):
                return create_company_expert_graph(tools_param)

            # Resume execution by passing Command(resume=approval_result)
            app_logger.info("[Approval Response] Resuming graph with Command(resume=approval_result)")

            async for event in execute_agent_prompt(
                prompt=Command(resume=approval_result),
                tools=tools,
                conversation_manager=company_expert_conversation_manager,
                create_graph_func=create_graph,
                agent_type="company_expert",
                conversation_id=request.conversation_id,
                user_id=user_id,
            ):
                event_type = event.get("event", "message")  # noqa: ignore principle linter  # SSE streaming
                event_data = event.get("data", {})  # noqa: ignore principle linter  # SSE streaming
                yield f"event: {event_type}\n"
                yield f"data: {json.dumps(event_data)}\n\n"

        except Exception as e:
            app_logger.error(f"Error resuming after approval: {e}", exc_info=True)
            yield "event: error\n"
            yield f"data: {json.dumps({'error': 'Failed to resume after approval'})}\n\n"

    app_logger.info("[Approval Response] Starting SSE stream to resume execution")

    return StreamingResponse(
        resume_sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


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
