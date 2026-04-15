"""Chat API routes — agent chat sessions and messages."""

from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, field_validator

from melting.api.response_handler import handle_exceptions
from melting.core.agent.agent_manager import agent_manager
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user

router = APIRouter()

ALLOWED_MODELS = {"claude-sonnet-4-6", "claude-haiku-4-5"}
ALLOWED_SESSION_STATUSES = {"active", "archived"}


class CreateChatSessionRequest(BaseModel):
    model: Optional[str] = None

    @field_validator("model")
    @classmethod
    def validate_model(cls, v):
        if v is not None and v not in ALLOWED_MODELS:
            raise ValueError(f"model must be one of: {', '.join(sorted(ALLOWED_MODELS))}")
        return v


class UpdateChatSessionRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v):
        if v is not None and len(v) > 200:
            raise ValueError("title must be 200 characters or fewer")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        if v is not None and v not in ALLOWED_SESSION_STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(ALLOWED_SESSION_STATUSES))}")
        return v


class SendMessageRequest(BaseModel):
    content: str
    page_context: Optional[Dict[str, Any]] = None


@router.post("", status_code=201)
@handle_exceptions
async def create_session(
    request: CreateChatSessionRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a new chat session."""
    session = await agent_manager.create_session(
        user_id=current_user.user_id,
        model=request.model,
    )
    return {"status": "success", "data": session}


@router.get("")
@handle_exceptions
async def list_sessions(
    status: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List chat sessions for the current user."""
    sessions = await agent_manager.list_sessions(
        user_id=current_user.user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return {"status": "success", "data": sessions}


@router.get("/{session_id}")
@handle_exceptions
async def get_session(
    session_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get a chat session by ID."""
    session = await agent_manager.get_session(
        session_id=session_id,
        user_id=current_user.user_id,
    )
    return {"status": "success", "data": session}


@router.patch("/{session_id}")
@handle_exceptions
async def update_session(
    session_id: str,
    request: UpdateChatSessionRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update a chat session's title or status."""
    session = await agent_manager.update_session(
        session_id=session_id,
        user_id=current_user.user_id,
        title=request.title,
        status=request.status,
    )
    return {"status": "success", "data": session}


@router.delete("/{session_id}", status_code=204)
@handle_exceptions
async def delete_session(
    session_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> None:
    """Delete a chat session and all its messages."""
    await agent_manager.delete_session(
        session_id=session_id,
        user_id=current_user.user_id,
    )


@router.post("/{session_id}/messages", status_code=201)
@handle_exceptions
async def send_message(
    session_id: str,
    request: SendMessageRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Send a user message and trigger an agent run."""
    run = await agent_manager.send_message(
        session_id=session_id,
        user_id=current_user.user_id,
        content=request.content,
        email=current_user.email,
        page_context=request.page_context,
    )
    return {"status": "success", "data": run}


@router.get("/{session_id}/messages")
@handle_exceptions
async def get_messages(
    session_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get message history for a chat session."""
    messages = await agent_manager.get_messages(
        session_id=session_id,
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )
    return {"status": "success", "data": messages}
