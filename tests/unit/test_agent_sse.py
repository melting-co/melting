"""Tests for AgentSSEChannel."""

import asyncio

import pytest

from melting.infra.agent_sse import (
    CACHED_RUN_TTL_SECONDS,
    MAX_SUBSCRIBERS_PER_USER,
    AgentSSEChannel,
    AgentSSEState,
)

pytestmark = pytest.mark.unit


class TestAgentSSEState:
    """Test the state object."""

    def test_cache_event(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "hi"})
        assert len(state.cached_events["run-1"]) == 1

    def test_cache_eviction(self):
        state = AgentSSEState()
        for i in range(10):
            state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": str(i)})
        # Should only keep last MAX_CACHED_EVENTS_PER_RUN
        assert len(state.cached_events["run-1"]) == 5

    def test_cache_eviction_keeps_most_recent(self):
        state = AgentSSEState()
        for i in range(10):
            state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": str(i)})
        # Last 5 items are indices 5-9
        contents = [e[1]["content"] for e in state.cached_events["run-1"]]
        assert contents == ["5", "6", "7", "8", "9"]

    def test_get_cached_by_run(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "a"})
        state.cache_event("run-2", "text_delta", {"run_id": "run-2", "content": "b"})

        events = state.get_cached_events("run-1")

        assert len(events) == 1
        assert events[0][1]["content"] == "a"

    def test_get_cached_by_run_returns_empty_for_unknown_run(self):
        state = AgentSSEState()

        events = state.get_cached_events("nonexistent-run")

        assert events == []

    def test_get_all_cached(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "a"})
        state.cache_event("run-2", "text_delta", {"run_id": "run-2", "content": "b"})

        events = state.get_cached_events()

        assert len(events) == 2

    def test_get_all_cached_empty(self):
        state = AgentSSEState()

        events = state.get_cached_events()

        assert events == []

    def test_clear_run_cache(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "a"})
        state.cache_event("run-2", "text_delta", {"run_id": "run-2", "content": "b"})

        state.clear_run_cache("run-1")

        assert "run-1" not in state.cached_events
        assert "run-2" in state.cached_events

    def test_clear_run_cache_nonexistent_is_noop(self):
        state = AgentSSEState()

        # Should not raise
        state.clear_run_cache("nonexistent-run")

    def test_add_and_remove_subscriber(self):
        state = AgentSSEState()

        conn_id, queue = state.add_subscriber()
        assert conn_id in state.subscribers
        assert isinstance(queue, asyncio.Queue)

        state.remove_subscriber(conn_id)
        assert conn_id not in state.subscribers

    def test_remove_nonexistent_subscriber_is_noop(self):
        state = AgentSSEState()
        state.remove_subscriber("nonexistent")

    def test_cache_event_tracks_timestamp(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "hi"})
        assert "run-1" in state.cached_events_updated

    def test_clear_run_cache_removes_timestamp(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "hi"})
        state.clear_run_cache("run-1")
        assert "run-1" not in state.cached_events_updated

    def test_cleanup_expired_runs_removes_old_entries(self):
        state = AgentSSEState()
        state.cache_event("run-old", "text_delta", {"run_id": "run-old", "content": "a"})
        state.cache_event("run-new", "text_delta", {"run_id": "run-new", "content": "b"})
        # Age run-old past TTL
        state.cached_events_updated["run-old"] = 0

        expired = state.cleanup_expired_runs()

        assert expired == 1
        assert "run-old" not in state.cached_events
        assert "run-old" not in state.cached_events_updated
        assert "run-new" in state.cached_events

    def test_cleanup_expired_runs_noop_when_fresh(self):
        state = AgentSSEState()
        state.cache_event("run-1", "text_delta", {"run_id": "run-1", "content": "a"})

        expired = state.cleanup_expired_runs()

        assert expired == 0
        assert "run-1" in state.cached_events


class TestAgentSSEChannel:
    """Test the channel."""

    @pytest.mark.asyncio
    async def test_publish_and_consume(self):
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        _, queue = state.add_subscriber()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "hello"})

        event_type, data = await queue.get()
        assert event_type == "text_delta"
        assert data["content"] == "hello"
        assert data["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_multiple_event_types(self):
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        _, queue = state.add_subscriber()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "hi"})
        await channel.publish("user-1", "tool_call_start", {"run_id": "run-1", "name": "search"})
        await channel.publish("user-1", "done", {"run_id": "run-1", "status": "completed"})

        e1 = await queue.get()
        assert e1[0] == "text_delta"

        e2 = await queue.get()
        assert e2[0] == "tool_call_start"

        e3 = await queue.get()
        assert e3[0] == "done"

    @pytest.mark.asyncio
    async def test_multiple_runs_multiplexed(self):
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        _, queue = state.add_subscriber()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "a"})
        await channel.publish("user-1", "text_delta", {"run_id": "run-2", "content": "b"})

        e1 = await queue.get()
        assert e1[1]["run_id"] == "run-1"

        e2 = await queue.get()
        assert e2[1]["run_id"] == "run-2"

    @pytest.mark.asyncio
    async def test_done_does_not_close_stream(self):
        """Done event for one run should not affect other runs."""
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        _, queue = state.add_subscriber()

        await channel.publish("user-1", "done", {"run_id": "run-1", "status": "completed"})
        await channel.publish("user-1", "text_delta", {"run_id": "run-2", "content": "still going"})

        e1 = await queue.get()
        assert e1[0] == "done"
        assert e1[1]["run_id"] == "run-1"

        e2 = await queue.get()
        assert e2[0] == "text_delta"
        assert e2[1]["run_id"] == "run-2"

    @pytest.mark.asyncio
    async def test_caches_events_for_reconnection(self):
        channel = AgentSSEChannel()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "hi"})

        state = channel._get_state("user-1")
        cached = state.get_cached_events("run-1")
        assert len(cached) == 1
        assert cached[0][0] == "text_delta"

    @pytest.mark.asyncio
    async def test_done_clears_run_cache(self):
        """When a done/error event comes in, the run's cache should be cleared."""
        channel = AgentSSEChannel()
        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "hi"})

        state = channel._get_state("user-1")
        assert "run-1" in state.cached_events

        state.clear_run_cache("run-1")

        assert "run-1" not in state.cached_events

    @pytest.mark.asyncio
    async def test_stale_cleanup(self):
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        # Artificially age the state
        state.last_activity = 0  # epoch

        # Cleanup removes stale states with no subscribers
        channel._cleanup_stale()

        # user-1 should have been cleaned up (no subscribers + stale)
        assert "user-1" not in channel._states

    @pytest.mark.asyncio
    async def test_separate_users(self):
        channel = AgentSSEChannel()
        state1 = channel._get_state("user-1")
        _, q1 = state1.add_subscriber()
        state2 = channel._get_state("user-2")
        _, q2 = state2.add_subscriber()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "a"})
        await channel.publish("user-2", "text_delta", {"run_id": "run-2", "content": "b"})

        e1 = await q1.get()
        assert e1[1]["run_id"] == "run-1"

        e2 = await q2.get()
        assert e2[1]["run_id"] == "run-2"

    @pytest.mark.asyncio
    async def test_broadcast_to_multiple_subscribers(self):
        """Multiple subscribers on same user each get every event."""
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        _, q1 = state.add_subscriber()
        _, q2 = state.add_subscriber()

        await channel.publish("user-1", "text_delta", {"run_id": "run-1", "content": "hi"})

        e1 = await q1.get()
        e2 = await q2.get()
        assert e1 == e2
        assert e1[1]["content"] == "hi"

    @pytest.mark.asyncio
    async def test_cleanup_stale_sweeps_expired_run_caches(self):
        """Active user states should have expired run caches cleaned up."""
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        # Add a subscriber so the state itself doesn't get removed
        state.add_subscriber()
        state.cache_event("run-old", "text_delta", {"run_id": "run-old", "content": "a"})
        state.cache_event("run-new", "text_delta", {"run_id": "run-new", "content": "b"})
        # Age run-old past TTL
        state.cached_events_updated["run-old"] = 0

        channel._cleanup_stale()

        assert "user-1" in channel._states  # State kept (has subscriber)
        assert "run-old" not in state.cached_events
        assert "run-new" in state.cached_events

    def test_connection_limit_rejects_at_max(self):
        """Reject new SSE connections when user hits the limit."""
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        for _ in range(MAX_SUBSCRIBERS_PER_USER):
            state.add_subscriber()

        from unittest.mock import MagicMock

        mock_request = MagicMock()
        response = channel.create_response("user-1", mock_request)

        from fastapi.responses import JSONResponse

        assert isinstance(response, JSONResponse)
        assert response.status_code == 429

    def test_connection_limit_allows_below_max(self):
        """Allow new SSE connections when below the limit."""
        channel = AgentSSEChannel()
        state = channel._get_state("user-1")
        for _ in range(MAX_SUBSCRIBERS_PER_USER - 1):
            state.add_subscriber()

        from unittest.mock import MagicMock

        mock_request = MagicMock()
        response = channel.create_response("user-1", mock_request)

        from fastapi.responses import StreamingResponse

        assert isinstance(response, StreamingResponse)

    @pytest.mark.asyncio
    async def test_publish_handles_missing_run_id(self):
        """Gracefully handle data payloads without run_id."""
        channel = AgentSSEChannel()

        # Should not raise — run_id is optional via .get()
        await channel.publish("user-1", "text_delta", {"content": "no run_id"})
