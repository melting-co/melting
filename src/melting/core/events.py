"""
In-process event bus for decoupling cross-domain side effects.

Domain managers emit typed events; handlers (e.g., task_manager) subscribe
at app startup. Events are awaited in the caller's context — no background
queues, no eventual consistency.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Coroutine, Optional

EventHandler = Callable[..., Coroutine[Any, Any, None]]


# ── Event types ──────────────────────────────────────────────


@dataclass(frozen=True)
class JobTracked:
    """Emitted when a user adds a job to their pipeline."""
    user_id: str
    job_id: str
    company_id: str
    job_title: str
    company_name: str


@dataclass(frozen=True)
class JobUntracked:
    """Emitted when a user removes a job from their pipeline."""
    user_id: str
    job_id: str


@dataclass(frozen=True)
class JobStatusChanged:
    """Emitted when a job's tracking status changes."""
    user_id: str
    job_id: str
    old_status: str
    new_status: str


@dataclass(frozen=True)
class CompanyUntracked:
    """Emitted when a user stops tracking a company."""
    user_id: str
    company_id: str


@dataclass(frozen=True)
class ContactUntracked:
    """Emitted when a user stops tracking a contact."""
    user_id: str
    contact_id: str
    was_enrolled: bool = False


@dataclass(frozen=True)
class InterviewScheduled:
    """Emitted when an interview is scheduled."""
    user_id: str
    interview_id: str
    company_id: str
    company_name: str
    job_id: Optional[str]
    scheduled_at: datetime
    priority: str = "high"


@dataclass(frozen=True)
class InterviewCompleted:
    """Emitted when an interview is completed."""
    user_id: str
    interview_id: str
    job_id: Optional[str]


@dataclass(frozen=True)
class InterviewCancelled:
    """Emitted when an interview is cancelled."""
    user_id: str
    interview_id: str
    job_id: Optional[str]


@dataclass(frozen=True)
class DraftCreated:
    """Emitted when an outreach draft is created."""
    user_id: str
    contact_id: str
    contact_name: str
    company_id: Optional[str]
    draft_id: str


@dataclass(frozen=True)
class DraftDeleted:
    """Emitted when an outreach draft is deleted."""
    user_id: str
    draft_id: str


@dataclass(frozen=True)
class MessageSent:
    """Emitted when an outreach message is sent."""
    user_id: str
    contact_id: str
    draft_id: str


@dataclass(frozen=True)
class ContactResponded:
    """Emitted when a contact responds to outreach."""
    user_id: str
    contact_id: str
    contact_name: str
    company_id: Optional[str]


@dataclass(frozen=True)
class ApplicationDraftSaved:
    """Emitted when an application draft is saved via extension."""
    user_id: str
    job_id: str
    job_title: str


# ── Bus ──────────────────────────────────────────────────────


class EventBus:
    """Simple in-process async event dispatcher."""

    def __init__(self):
        self._handlers: dict[type, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: EventHandler):
        """Register a handler for an event type."""
        self._handlers[event_type].append(handler)

    async def emit(self, event):
        """Dispatch event to all subscribed handlers, in order."""
        handlers = self._handlers[type(event)]
        for handler in handlers:
            await handler(event)

    def clear(self):
        """Remove all subscriptions. Used in tests."""
        self._handlers.clear()

    @property
    def handler_count(self) -> int:
        """Total number of registered handlers across all event types."""
        return sum(len(h) for h in self._handlers.values())


event_bus = EventBus()
