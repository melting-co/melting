"""
Unit tests for the in-process event bus.

Tests: subscribe, emit, multiple handlers, error propagation, no-handler no-op,
clear, typed dispatch (events only go to matching subscribers).
"""

import pytest
from datetime import datetime, timezone

from melting.core.events import (
    EventBus,
    JobTracked,
    JobUntracked,
    InterviewScheduled,
    CompanyUntracked,
    ContactUntracked,
    DraftCreated,
    DraftDeleted,
    MessageSent,
    ContactResponded,
    event_bus,
)


@pytest.fixture
def bus():
    """Fresh EventBus for each test."""
    return EventBus()


# ── Core dispatch ────────────────────────────────────────────


class TestSubscribeAndEmit:

    @pytest.mark.asyncio
    async def test_handler_receives_event(self, bus):
        received = []

        async def handler(event):
            received.append(event)

        bus.subscribe(JobTracked, handler)
        event = JobTracked(
            user_id="u1", job_id="j1", company_id="c1",
            job_title="Engineer", company_name="Acme",
        )
        await bus.emit(event)

        assert len(received) == 1
        assert received[0] is event

    @pytest.mark.asyncio
    async def test_multiple_handlers_called_in_order(self, bus):
        order = []

        async def first(event):
            order.append("first")

        async def second(event):
            order.append("second")

        bus.subscribe(JobTracked, first)
        bus.subscribe(JobTracked, second)
        await bus.emit(JobTracked(
            user_id="u1", job_id="j1", company_id="c1",
            job_title="Engineer", company_name="Acme",
        ))

        assert order == ["first", "second"]

    @pytest.mark.asyncio
    async def test_no_handlers_is_noop(self, bus):
        # Should not raise
        await bus.emit(JobTracked(
            user_id="u1", job_id="j1", company_id="c1",
            job_title="Engineer", company_name="Acme",
        ))

    @pytest.mark.asyncio
    async def test_typed_dispatch_only_matching_handlers(self, bus):
        job_events = []
        interview_events = []

        async def job_handler(event):
            job_events.append(event)

        async def interview_handler(event):
            interview_events.append(event)

        bus.subscribe(JobTracked, job_handler)
        bus.subscribe(InterviewScheduled, interview_handler)

        await bus.emit(JobTracked(
            user_id="u1", job_id="j1", company_id="c1",
            job_title="Engineer", company_name="Acme",
        ))

        assert len(job_events) == 1
        assert len(interview_events) == 0


# ── Error propagation ───────────────────────────────────────


class TestErrorPropagation:

    @pytest.mark.asyncio
    async def test_handler_exception_propagates(self, bus):
        async def broken_handler(event):
            raise ValueError("handler failed")

        bus.subscribe(JobTracked, broken_handler)

        with pytest.raises(ValueError, match="handler failed"):
            await bus.emit(JobTracked(
                user_id="u1", job_id="j1", company_id="c1",
                job_title="Engineer", company_name="Acme",
            ))

    @pytest.mark.asyncio
    async def test_first_handler_error_stops_later_handlers(self, bus):
        called = []

        async def fail(event):
            raise RuntimeError("fail")

        async def should_not_run(event):
            called.append("ran")

        bus.subscribe(JobTracked, fail)
        bus.subscribe(JobTracked, should_not_run)

        with pytest.raises(RuntimeError):
            await bus.emit(JobTracked(
                user_id="u1", job_id="j1", company_id="c1",
                job_title="Engineer", company_name="Acme",
            ))

        assert called == []


# ── Utility methods ──────────────────────────────────────────


class TestUtilities:

    def test_clear_removes_all_handlers(self, bus):
        async def handler(event):
            pass

        bus.subscribe(JobTracked, handler)
        bus.subscribe(InterviewScheduled, handler)
        assert bus.handler_count == 2

        bus.clear()
        assert bus.handler_count == 0

    def test_handler_count(self, bus):
        async def handler(event):
            pass

        assert bus.handler_count == 0
        bus.subscribe(JobTracked, handler)
        assert bus.handler_count == 1
        bus.subscribe(JobTracked, handler)
        assert bus.handler_count == 2


# ── Event dataclass tests ───────────────────────────────────


class TestEventTypes:

    def test_job_tracked_is_frozen(self):
        event = JobTracked(
            user_id="u1", job_id="j1", company_id="c1",
            job_title="Engineer", company_name="Acme",
        )
        with pytest.raises(AttributeError):
            event.user_id = "u2"

    def test_all_event_types_are_frozen_dataclasses(self):
        """Every event type should be immutable."""
        from melting.core import events
        import dataclasses

        event_classes = [
            getattr(events, name)
            for name in dir(events)
            if isinstance(getattr(events, name), type)
            and dataclasses.is_dataclass(getattr(events, name))
        ]

        assert len(event_classes) > 0, "Should find at least one event dataclass"
        for cls in event_classes:
            assert cls.__dataclass_params__.frozen, f"{cls.__name__} should be frozen"


# ── Singleton ────────────────────────────────────────────────


class TestSingleton:

    def test_module_level_event_bus_exists(self):
        assert event_bus is not None
        assert isinstance(event_bus, EventBus)
