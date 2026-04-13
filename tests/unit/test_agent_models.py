"""Tests for agent system models."""

import pytest

pytestmark = pytest.mark.unit

from melting.core.agent.models import (
    AgentRun,
    AgentRunStatus,
    AgentRunType,
    ChatMessage,
    ChatSession,
)


class TestAgentRunStatus:
    """Test AgentRunStatus enum and transitions."""

    def test_all_values(self):
        assert set(s.value for s in AgentRunStatus) == {
            "queued", "running", "review_pending", "completed",
            "failed", "cancelled", "interrupted",
        }

    # Valid transitions
    def test_queued_to_running(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.QUEUED, AgentRunStatus.RUNNING)

    def test_queued_to_cancelled(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.QUEUED, AgentRunStatus.CANCELLED)

    def test_running_to_review_pending(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.REVIEW_PENDING)

    def test_running_to_completed(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.COMPLETED)

    def test_running_to_failed(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.FAILED)

    def test_running_to_cancelled(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.CANCELLED)

    def test_running_to_interrupted(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.INTERRUPTED)

    def test_review_pending_to_running(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.REVIEW_PENDING, AgentRunStatus.RUNNING)

    def test_review_pending_to_cancelled(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.REVIEW_PENDING, AgentRunStatus.CANCELLED)

    def test_review_pending_to_interrupted(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.REVIEW_PENDING, AgentRunStatus.INTERRUPTED)

    def test_failed_to_queued(self):
        assert AgentRunStatus.can_transition(AgentRunStatus.FAILED, AgentRunStatus.QUEUED)

    # Invalid transitions
    def test_completed_is_terminal(self):
        for status in AgentRunStatus:
            assert not AgentRunStatus.can_transition(AgentRunStatus.COMPLETED, status)

    def test_cancelled_is_terminal(self):
        for status in AgentRunStatus:
            assert not AgentRunStatus.can_transition(AgentRunStatus.CANCELLED, status)

    def test_interrupted_is_terminal(self):
        for status in AgentRunStatus:
            assert not AgentRunStatus.can_transition(AgentRunStatus.INTERRUPTED, status)

    def test_queued_cannot_skip_to_completed(self):
        assert not AgentRunStatus.can_transition(AgentRunStatus.QUEUED, AgentRunStatus.COMPLETED)

    def test_queued_cannot_skip_to_failed(self):
        assert not AgentRunStatus.can_transition(AgentRunStatus.QUEUED, AgentRunStatus.FAILED)

    def test_running_cannot_go_back_to_queued(self):
        assert not AgentRunStatus.can_transition(AgentRunStatus.RUNNING, AgentRunStatus.QUEUED)


class TestAgentRunType:
    def test_values(self):
        assert AgentRunType.CHAT.value == "chat"
        assert AgentRunType.WORKFLOW.value == "workflow"


class TestChatSession:
    def test_create_with_defaults(self):
        session = ChatSession(id="abc-123", user_id="user-456")
        assert session.id == "abc-123"
        assert session.user_id == "user-456"
        assert session.status == "active"
        assert session.model == "claude-sonnet-4-6"
        assert session.title is None

    def test_uuid_conversion(self):
        import uuid
        uid = uuid.uuid4()
        session = ChatSession(id=uid, user_id=uid)
        assert isinstance(session.id, str)
        assert isinstance(session.user_id, str)


class TestChatMessage:
    def test_create_user_message(self):
        msg = ChatMessage(
            id="msg-1", session_id="sess-1", role="user",
            content="Hello"
        )
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.agent_run_id is None
        assert msg.tool_calls is None

    def test_create_assistant_message_with_tools(self):
        msg = ChatMessage(
            id="msg-2", session_id="sess-1", role="assistant",
            content="Let me search", agent_run_id="run-1",
            tool_calls=[{"name": "search", "id": "t1", "input": {}, "builtin": False}],
            model="claude-sonnet-4-6",
            input_tokens=100, output_tokens=50
        )
        assert msg.agent_run_id == "run-1"
        assert msg.tool_calls == [{"name": "search", "id": "t1", "input": {}, "builtin": False}]
        assert msg.input_tokens == 100


class TestAgentRun:
    def test_create_with_defaults(self):
        run = AgentRun(id="run-1", user_id="user-1", model="claude-sonnet-4-6")
        assert run.status == "queued"
        assert run.type == "chat"
        assert run.retry_count == 0
        assert run.total_input_tokens == 0
        assert run.total_cost_cents == 0
        assert run.tool_call_count == 0

    def test_create_workflow_run(self):
        run = AgentRun(
            id="run-2", user_id="user-1", model="claude-haiku-4-5",
            type="workflow", workflow_name="hunt_company",
            workflow_params={"company_name": "Stripe"}
        )
        assert run.type == "workflow"
        assert run.workflow_name == "hunt_company"
        assert run.workflow_params == {"company_name": "Stripe"}

    def test_optional_uuid_fields(self):
        run = AgentRun(
            id="run-3", user_id="user-1", model="claude-sonnet-4-6",
            session_id=None, company_id=None
        )
        assert run.session_id is None
        assert run.company_id is None
