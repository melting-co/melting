"""
Agent System Models

Enums and entity models for the agent chat system.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, field_validator

from melting.core.models.utils import convert_uuid, jsonb_to_dict


class AgentRunStatus(str, Enum):
    """Agent run lifecycle status.

    State transitions:
    - (new) → queued: All slots full
    - (new) → running: Slot available
    - queued → running: Slot freed
    - queued → cancelled: User cancels
    - running → review_pending: Agent emits review gate
    - running → completed: Session idle (final)
    - running → failed: Session error/terminated
    - running → cancelled: User cancels
    - running → interrupted: Server restart
    - review_pending → running: User submits review
    - review_pending → cancelled: User cancels
    - review_pending → interrupted: Server restart
    - failed → queued: User retries (max 3)
    """
    QUEUED = "queued"
    RUNNING = "running"
    REVIEW_PENDING = "review_pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"

    @staticmethod
    def can_transition(from_status: "AgentRunStatus", to_status: "AgentRunStatus") -> bool:
        """Check if a status transition is valid per the state machine."""
        if from_status not in _VALID_TRANSITIONS:
            return False
        return to_status in _VALID_TRANSITIONS[from_status]


class AgentRunType(str, Enum):
    """Type of agent run."""
    CHAT = "chat"
    WORKFLOW = "workflow"


# Valid state transitions (from → set of valid targets)
_VALID_TRANSITIONS: Dict[AgentRunStatus, set] = {
    AgentRunStatus.QUEUED: {
        AgentRunStatus.RUNNING,
        AgentRunStatus.CANCELLED,
    },
    AgentRunStatus.RUNNING: {
        AgentRunStatus.RUNNING,  # allows field updates (e.g. ma_session_id) without status change
        AgentRunStatus.REVIEW_PENDING,
        AgentRunStatus.COMPLETED,
        AgentRunStatus.FAILED,
        AgentRunStatus.CANCELLED,
        AgentRunStatus.INTERRUPTED,
    },
    AgentRunStatus.REVIEW_PENDING: {
        AgentRunStatus.RUNNING,
        AgentRunStatus.CANCELLED,
        AgentRunStatus.INTERRUPTED,
    },
    AgentRunStatus.FAILED: {
        AgentRunStatus.QUEUED,  # retry
    },
}


class ChatSession(BaseModel):
    """Maps to: chat_sessions table."""
    id: str
    user_id: str
    title: Optional[str] = None
    status: str = "active"
    model: str = "claude-sonnet-4-6"
    ma_agent_id: Optional[str] = None
    ma_session_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator("id", "user_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)


class ChatMessage(BaseModel):
    """Maps to: chat_messages table."""
    id: str
    session_id: str
    agent_run_id: Optional[str] = None
    role: str
    content: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None
    model: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_cents: Optional[Decimal] = None
    created_at: Optional[datetime] = None

    @field_validator("id", "session_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @field_validator("agent_run_id", mode="before")
    @classmethod
    def convert_optional_uuid(cls, v):
        return convert_uuid(v) if v is not None else None

    @field_validator("tool_calls", "tool_results", mode="before")
    @classmethod
    def parse_jsonb_list(cls, v):
        if v is None:
            return None
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v


class AgentRun(BaseModel):
    """Maps to: agent_runs table."""
    id: str
    user_id: str
    session_id: Optional[str] = None
    company_id: Optional[str] = None
    ma_session_id: Optional[str] = None
    type: str = AgentRunType.CHAT.value
    status: str = AgentRunStatus.QUEUED.value
    workflow_name: Optional[str] = None
    workflow_params: Optional[Dict[str, Any]] = None
    review_items: Optional[List[Dict[str, Any]]] = None
    model: str = "claude-sonnet-4-6"
    error: Optional[str] = None
    retry_count: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_cents: Decimal = Decimal("0")
    tool_call_count: int = 0
    session_hours: Decimal = Decimal("0")
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator("id", "user_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @field_validator("session_id", "company_id", mode="before")
    @classmethod
    def convert_optional_uuids(cls, v):
        return convert_uuid(v) if v is not None else None

    @field_validator("workflow_params", mode="before")
    @classmethod
    def parse_jsonb(cls, v):
        return jsonb_to_dict(v)

    @field_validator("review_items", mode="before")
    @classmethod
    def parse_review_items(cls, v):
        if v is None:
            return None
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v
