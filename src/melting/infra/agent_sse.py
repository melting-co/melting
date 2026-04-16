"""Multiplexed SSE channel for agent events.

Extends the SSEChannel pattern but supports multiple event types
and doesn't auto-close when individual runs complete. One connection
per user, all active runs multiplexed on the same stream.

Uses broadcast fan-out: publish() puts events into every active
subscriber queue, so competing connections (StrictMode, reconnects)
each see all events.
"""
import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse, StreamingResponse

from melting.infra.logging import app_logger

STALE_STATE_TTL_SECONDS = 300  # 5 minutes
MAX_CACHED_EVENTS_PER_RUN = 5  # Cache last N events per run for reconnection
CACHED_RUN_TTL_SECONDS = 600  # 10 minutes — evict stale run caches even without done/error
KEEPALIVE_INTERVAL_SECONDS = 15
MAX_SUBSCRIBERS_PER_USER = 5  # Hard cap on concurrent SSE connections per user


@dataclass
class AgentSSEState:
    """SSE state for a user's agent event stream."""

    # Broadcast: each connection gets its own queue
    subscribers: Dict[str, asyncio.Queue] = field(default_factory=dict)
    # Cache recent events per run_id for late-connecting clients
    cached_events: Dict[str, List[Tuple[str, dict]]] = field(default_factory=dict)
    # Track when each run's cache was last updated
    cached_events_updated: Dict[str, float] = field(default_factory=dict)
    last_activity: float = field(default_factory=time.time)
    created_at: float = field(default_factory=time.time)

    def add_subscriber(self) -> Tuple[str, asyncio.Queue]:
        conn_id = uuid.uuid4().hex[:8]
        q: asyncio.Queue = asyncio.Queue()
        self.subscribers[conn_id] = q
        return conn_id, q

    def remove_subscriber(self, conn_id: str) -> None:
        self.subscribers.pop(conn_id, None)

    def cache_event(self, run_id: str, event_type: str, data: dict) -> None:
        """Cache event for late-connecting clients."""
        if run_id not in self.cached_events:
            self.cached_events[run_id] = []
        self.cached_events[run_id].append((event_type, data))
        if len(self.cached_events[run_id]) > MAX_CACHED_EVENTS_PER_RUN:
            self.cached_events[run_id] = self.cached_events[run_id][-MAX_CACHED_EVENTS_PER_RUN:]
        now = time.time()
        self.cached_events_updated[run_id] = now
        self.last_activity = now

    def get_cached_events(self, run_id: Optional[str] = None) -> List[Tuple[str, dict]]:
        """Get cached events, optionally filtered by run_id."""
        if run_id:
            return self.cached_events[run_id] if run_id in self.cached_events else []
        all_events = []
        for events in self.cached_events.values():
            all_events.extend(events)
        return all_events

    def clear_run_cache(self, run_id: str) -> None:
        """Clear cached events for a completed/failed run."""
        self.cached_events.pop(run_id, None)
        self.cached_events_updated.pop(run_id, None)

    def cleanup_expired_runs(self) -> int:
        """Remove cached events for runs that haven't been updated within TTL."""
        now = time.time()
        expired = [
            run_id
            for run_id, updated_at in self.cached_events_updated.items()
            if (now - updated_at) > CACHED_RUN_TTL_SECONDS
        ]
        for run_id in expired:
            self.cached_events.pop(run_id, None)
            self.cached_events_updated.pop(run_id, None)
        return len(expired)


class AgentSSEChannel:
    """
    Multiplexed SSE channel for agent events.

    Broadcast fan-out: each SSE connection gets its own queue.
    publish() puts events into every active queue for that user.
    """

    def __init__(self):
        self._states: Dict[str, AgentSSEState] = {}

    def _get_state(self, user_id: str) -> AgentSSEState:
        """Get or create SSE state for a user.

        Safe without a lock — asyncio is single-threaded, so dict
        reads/writes don't race. Stale cleanup runs in _cleanup_stale().
        """
        if user_id not in self._states:
            self._states[user_id] = AgentSSEState()
        return self._states[user_id]

    def _cleanup_stale(self) -> None:
        """Remove stale states and expired run caches."""
        now = time.time()
        stale_keys = [
            k for k, v in self._states.items()
            if not v.subscribers and (now - v.last_activity) > STALE_STATE_TTL_SECONDS
        ]
        for k in stale_keys:
            del self._states[k]
            app_logger.debug(f"Cleaned up stale AgentSSE state for user {k}")

        # Clean expired run caches in active states
        for user_id, state in self._states.items():
            expired = state.cleanup_expired_runs()
            if expired:
                app_logger.debug(f"Cleaned up {expired} expired run cache(s) for user {user_id}")

    async def publish(self, user_id: str, event_type: str, data: dict) -> None:
        """Publish an event to ALL active SSE connections for this user."""
        state = self._get_state(user_id)

        run_id = data.get("run_id")

        if event_type in ("done", "error"):
            state.clear_run_cache(run_id)
        else:
            state.cache_event(run_id, event_type, data)

        # Broadcast to every subscriber queue
        for queue in state.subscribers.values():
            await queue.put((event_type, data))

        app_logger.debug(
            f"Published AgentSSE [{event_type}] to {len(state.subscribers)} sub(s) "
            f"for user {user_id}, run {run_id}"
        )

    def create_response(self, user_id: str, request: Request) -> StreamingResponse | JSONResponse:
        """Create multiplexed SSE StreamingResponse for a user."""
        state = self._get_state(user_id)
        if len(state.subscribers) >= MAX_SUBSCRIBERS_PER_USER:
            app_logger.warning(
                f"AgentSSE connection rejected for user {user_id}: "
                f"{len(state.subscribers)} active connections (limit {MAX_SUBSCRIBERS_PER_USER})"
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many active SSE connections"},
            )

        async def event_generator():
            self._cleanup_stale()
            state = self._get_state(user_id)
            conn_id, queue = state.add_subscriber()
            app_logger.info(
                f"AgentSSE connection opened (conn={conn_id}, "
                f"subscribers={len(state.subscribers)}) for user {user_id}"
            )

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
                            queue.get(), timeout=KEEPALIVE_INTERVAL_SECONDS
                        )
                        yield f"event: {event_type}\ndata: {json.dumps(data, default=str)}\n\n"

                        if event_type in ("done", "error") and "run_id" in data:
                            state.clear_run_cache(data["run_id"])

                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"

            except asyncio.CancelledError:
                app_logger.debug(f"AgentSSE client disconnected (conn={conn_id})")
            finally:
                state.remove_subscriber(conn_id)
                app_logger.info(
                    f"AgentSSE connection closed (conn={conn_id}, "
                    f"remaining={len(state.subscribers)}) for user {user_id}"
                )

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
