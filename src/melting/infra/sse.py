"""Server-Sent Events (SSE) infrastructure for real-time updates."""
import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Set, Union

from fastapi import Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from melting.infra.logging import app_logger

STALE_STATE_TTL_SECONDS = 300  # 5 minutes


@dataclass
class SSEState:
    """
    SSE state for an entity's events.

    Stores both the event queue and last event for race condition handling
    (when webhook arrives before client connects).
    """

    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    last_event: Optional[dict] = None
    last_event_time: float = field(default_factory=time.time)
    created_at: float = field(default_factory=time.time)

    def is_last_event_valid(self, ttl_seconds: float = 60.0) -> bool:
        """Check if last event is still valid (within TTL)."""
        if self.last_event is None:
            return False
        return (time.time() - self.last_event_time) < ttl_seconds


class SSEChannel:
    """
    Manages SSE state for a category of events.

    Handles:
    - State storage per entity (company_id, job_id, etc.)
    - Thread-safe access with async lock
    - Automatic cleanup of stale states
    - Race condition handling (cached last event)
    - Keepalive messages

    Usage:
        job_scrape_channel = SSEChannel("job_scrape")

        # Publish from webhook/manager
        await job_scrape_channel.publish(company_id, {"status": "success", "job_count": 15})

        # Create SSE endpoint
        return job_scrape_channel.create_response(company_id, request)
    """

    def __init__(self, event_name: str, completion_statuses: Optional[Set[str]] = None):
        """
        Initialize an SSE channel.

        Args:
            event_name: Name used in SSE event field (e.g., "job_scrape")
            completion_statuses: Set of status values that indicate completion.
                                 Defaults to {"success", "failed"}.
        """
        self.event_name = event_name
        self.completion_statuses = completion_statuses or {"success", "failed"}
        self._states: Dict[str, SSEState] = {}
        self._lock = asyncio.Lock()

    async def _get_state(self, entity_id: str) -> SSEState:
        """Get or create SSE state for an entity."""
        async with self._lock:
            # Cleanup stale states while we have the lock
            now = time.time()
            stale_keys = [
                k
                for k, v in self._states.items()
                if v.queue.empty() and (now - v.last_event_time) > STALE_STATE_TTL_SECONDS
            ]
            for k in stale_keys:
                del self._states[k]

            if entity_id not in self._states:
                self._states[entity_id] = SSEState()
            return self._states[entity_id]

    async def publish(self, entity_id: str, event: Union[dict, BaseModel]) -> None:
        """
        Publish event to SSE subscribers.

        Also stores the event so late-connecting clients can receive it.
        Accepts both dict and Pydantic models (models are converted to dict).
        """
        # Convert Pydantic model to dict if needed
        event_dict: Dict[str, Any] = (
            event.model_dump() if isinstance(event, BaseModel) else event
        )

        state = await self._get_state(entity_id)
        state.last_event = event_dict
        state.last_event_time = time.time()
        await state.queue.put(event_dict)
        app_logger.info(
            f"Published SSE event [{self.event_name}] for {entity_id}: {event_dict.get('status')}"
        )

    def create_response(self, entity_id: str, request: Request) -> StreamingResponse:
        """
        Create SSE StreamingResponse for an entity.

        Handles:
        - Race condition: returns cached event if webhook arrived before client connected
        - Keepalive messages every 30 seconds
        - Clean disconnection handling
        """

        async def event_generator():
            state = await self._get_state(entity_id)
            app_logger.info(
                f"SSE connection opened [{self.event_name}] for {entity_id}, "
                f"last_event_valid={state.is_last_event_valid()}"
            )

            # Check if we missed the event (race condition handling)
            if state.is_last_event_valid():
                event = state.last_event
                app_logger.info(
                    f"SSE returning cached [{self.event_name}] for {entity_id}: {event.get('status')}"
                )
                yield f"event: {self.event_name}\ndata: {json.dumps(event, default=str)}\n\n"
                if event.get("status") in self.completion_statuses:
                    return

            try:
                while True:
                    if await request.is_disconnected():
                        break

                    try:
                        # Wait for event with timeout
                        event = await asyncio.wait_for(state.queue.get(), timeout=30)
                        yield f"event: {self.event_name}\ndata: {json.dumps(event, default=str)}\n\n"

                        # After receiving completion event, close connection
                        if event.get("status") in self.completion_statuses:
                            break

                    except asyncio.TimeoutError:
                        # Send keepalive comment
                        yield ": keepalive\n\n"
            except asyncio.CancelledError:  # noqa: SSE client disconnect is expected
                app_logger.debug(f"SSE client disconnected [{self.event_name}] for {entity_id}")

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",  # Disable nginx buffering
            },
        )
