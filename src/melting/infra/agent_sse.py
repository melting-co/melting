"""Multiplexed SSE channel for agent events.

Extends the SSEChannel pattern but supports multiple event types
and doesn't auto-close when individual runs complete. One connection
per user, all active runs multiplexed on the same stream.
"""
import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from fastapi import Request
from fastapi.responses import StreamingResponse

from melting.infra.logging import app_logger

STALE_STATE_TTL_SECONDS = 300  # 5 minutes
MAX_CACHED_EVENTS_PER_RUN = 5  # Cache last N events per run for reconnection


@dataclass
class AgentSSEState:
    """SSE state for a user's agent event stream."""

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    # Cache recent events per run_id for late-connecting clients
    cached_events: Dict[str, List[Tuple[str, dict]]] = field(default_factory=dict)
    last_activity: float = field(default_factory=time.time)
    created_at: float = field(default_factory=time.time)

    def cache_event(self, run_id: str, event_type: str, data: dict) -> None:
        """Cache event for late-connecting clients."""
        if run_id not in self.cached_events:
            self.cached_events[run_id] = []
        self.cached_events[run_id].append((event_type, data))
        # Keep only last N events per run
        if len(self.cached_events[run_id]) > MAX_CACHED_EVENTS_PER_RUN:
            self.cached_events[run_id] = self.cached_events[run_id][-MAX_CACHED_EVENTS_PER_RUN:]
        self.last_activity = time.time()

    def get_cached_events(self, run_id: Optional[str] = None) -> List[Tuple[str, dict]]:
        """Get cached events, optionally filtered by run_id."""
        if run_id:
            return self.cached_events[run_id] if run_id in self.cached_events else []
        # Return all cached events across all runs
        all_events = []
        for events in self.cached_events.values():
            all_events.extend(events)
        return all_events

    def clear_run_cache(self, run_id: str) -> None:
        """Clear cached events for a completed/failed run."""
        self.cached_events.pop(run_id, None)


class AgentSSEChannel:
    """
    Multiplexed SSE channel for agent events.

    Key differences from SSEChannel:
    - Supports multiple SSE event types (text_delta, tool_call_start, etc.)
    - Does NOT auto-close when individual runs complete
    - Keyed by user_id (one connection per user)
    - All events include run_id for frontend demuxing

    Usage:
        agent_sse_channel = AgentSSEChannel()

        # Publish from agent client
        await agent_sse_channel.publish(
            user_id, "text_delta",
            {"run_id": "abc-123", "content": "Hello"}
        )

        # Create SSE endpoint
        return agent_sse_channel.create_response(user_id, request)
    """

    def __init__(self):
        self._states: Dict[str, AgentSSEState] = {}
        self._lock = asyncio.Lock()

    async def _get_state(self, user_id: str) -> AgentSSEState:
        """Get or create SSE state for a user."""
        async with self._lock:
            # Cleanup stale states
            now = time.time()
            stale_keys = [
                k for k, v in self._states.items()
                if v.queue.empty() and (now - v.last_activity) > STALE_STATE_TTL_SECONDS
            ]
            for k in stale_keys:
                del self._states[k]
                app_logger.debug(f"Cleaned up stale AgentSSE state for user {k}")

            if user_id not in self._states:
                self._states[user_id] = AgentSSEState()
            return self._states[user_id]

    async def publish(self, user_id: str, event_type: str, data: dict) -> None:
        """
        Publish an event to a user's SSE stream.

        Args:
            user_id: Target user
            event_type: SSE event name (text_delta, tool_call_start, etc.)
            data: Event payload (must include run_id)
        """
        state = await self._get_state(user_id)

        run_id = data["run_id"]

        if event_type in ("done", "error"):
            # Run finished — clear cache so reconnecting clients don't replay stale events
            state.clear_run_cache(run_id)
        else:
            # Cache for late-connecting clients
            state.cache_event(run_id, event_type, data)

        # Put on queue for active connections
        await state.queue.put((event_type, data))

        app_logger.debug(
            f"Published AgentSSE [{event_type}] for user {user_id}, run {run_id}"
        )

    def create_response(self, user_id: str, request: Request) -> StreamingResponse:
        """
        Create multiplexed SSE StreamingResponse for a user.

        The stream stays open until the client disconnects.
        Individual run 'done' events are forwarded but don't close the stream.
        """

        async def event_generator():
            state = await self._get_state(user_id)
            app_logger.info(f"AgentSSE connection opened for user {user_id}")

            # Send cached events for any active runs (reconnection support)
            all_cached = state.get_cached_events()
            for event_type, data in all_cached:
                yield f"event: {event_type}\ndata: {json.dumps(data, default=str)}\n\n"

            try:
                while True:
                    if await request.is_disconnected():
                        break

                    try:
                        event_type, data = await asyncio.wait_for(
                            state.queue.get(), timeout=30
                        )
                        yield f"event: {event_type}\ndata: {json.dumps(data, default=str)}\n\n"

                        # Clean up cache when a run finishes (done or error)
                        # But do NOT close the stream
                        if event_type in ("done", "error"):
                            state.clear_run_cache(data["run_id"])

                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"

            except asyncio.CancelledError:  # noqa: SSE client disconnect is expected
                app_logger.debug(f"AgentSSE client disconnected for user {user_id}")

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )


# Singleton instance
agent_sse_channel = AgentSSEChannel()
