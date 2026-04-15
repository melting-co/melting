"""Agent routes — agent run management and SSE stream."""

from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from melting.api.response_handler import handle_exceptions
from melting.core.agent.agent_manager import agent_manager
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.infra.agent_sse import agent_sse_channel

router = APIRouter()


@router.get("/runs")
@handle_exceptions
async def list_runs(
    status: Optional[Literal["running", "review_pending", "completed", "failed", "cancelled", "interrupted"]] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List agent runs for the current user."""
    runs = await agent_manager.list_runs(
        user_id=current_user.user_id,
        status=status,
        limit=limit,
    )
    return {"status": "success", "data": runs}


@router.post("/runs/{run_id}/cancel")
@handle_exceptions
async def cancel_run(
    run_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Cancel an agent run."""
    run = await agent_manager.cancel_run(
        run_id=run_id,
        user_id=current_user.user_id,
    )
    return {"status": "success", "data": run}


@router.get("/stream")
async def agent_stream(  # noqa: handle_exceptions — SSE stream returns StreamingResponse, not JSON
    request: Request,
    current_user: RequestContext = Depends(get_current_user),
) -> StreamingResponse | JSONResponse:
    """Multiplexed SSE stream for agent events."""
    return agent_sse_channel.create_response(current_user.user_id, request)
